from flask import Flask, render_template, request, jsonify, redirect, session, url_for
from google import genai
from google.genai import types
import json
import re
import time
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from config import Config
import hashlib
import pickle
import os

app = Flask(__name__)
app.config.from_object(Config)

MODEL = 'gemini-3.8-flash'
ON_VERCEL = bool(os.environ.get('VERCEL'))
PLANS_PER_DAY = 5  # for each visitor, so nobody can use up the Gemini quota
INDIA = timezone(timedelta(hours=5, minutes=30))

# Simple cache implementation. On Vercel only the temporary folder can be written to.
CACHE_DIR = os.path.join(tempfile.gettempdir(), 'fitness-cache') if ON_VERCEL else 'cache'
os.makedirs(CACHE_DIR, exist_ok=True)

def get_cache_key(user_data):
    """Generate cache key from user data"""
    data_str = json.dumps(user_data, sort_keys=True)
    return hashlib.md5(data_str.encode()).hexdigest()

def get_cached_plan(cache_key):
    """Get cached plan if exists and not expired"""
    cache_file = os.path.join(CACHE_DIR, f"{cache_key}.pkl")
    if os.path.exists(cache_file):
        # Check if cache is older than 1 hour
        if time.time() - os.path.getmtime(cache_file) < 3600:
            with open(cache_file, 'rb') as f:
                return pickle.load(f)
    return None

def save_cached_plan(cache_key, plan):
    """Save plan to cache"""
    cache_file = os.path.join(CACHE_DIR, f"{cache_key}.pkl")
    with open(cache_file, 'wb') as f:
        pickle.dump(plan, f)

def generate_quick_plan(user_data):
    """Generate a quick basic plan while waiting for AI"""
    goal = user_data.get('goal', 'general_fitness')
    level = user_data.get('fitness_level', 'beginner')
    
    quick_plans = {
        'weight_loss': {
            'workout': "30-min cardio + bodyweight exercises",
            'diet': "High protein, calorie deficit with balanced meals"
        },
        'muscle_gain': {
            'workout': "Strength training 4x/week with progressive overload",
            'diet': "Calorie surplus with 1.6g protein per kg bodyweight"
        },
        'general_fitness': {
            'workout': "Mix of cardio and strength training 3-4x/week",
            'diet': "Balanced diet with whole foods and proper hydration"
        }
    }
    
    plan = quick_plans.get(goal, quick_plans['general_fitness'])
    return {
        'quick_plan': plan,
        'message': 'Generating your personalized plan...'
    }

SECTIONS = {'WORKOUT': 'workout_plan', 'DIET': 'diet_plan', 'TIPS': 'recommendations', 'RECOMMENDATIONS': 'recommendations'}

def parse_ai_response(text):
    """Split the AI response into the three tabs"""
    # Drop markdown marks, which would show up as stray symbols
    text = re.sub(r'\*\*|^#+ *', '', text, flags=re.MULTILINE).strip()
    plan = {'generated_at': datetime.now(INDIA).strftime('%Y-%m-%d %H:%M:%S')}
    
    # Headings are in capitals at the start of a line, such as "DIET:" or "WORKOUT PLAN:"
    parts = re.split(r'^ *(WORKOUT|DIET|TIPS|RECOMMENDATIONS)(?: PLAN)?(?: *:| *$)', text, flags=re.MULTILINE)
    for heading, content in zip(parts[1::2], parts[2::2]):
        if content.strip():
            plan[SECTIONS[heading]] = content.strip()
    
    if 'workout_plan' not in plan and 'diet_plan' not in plan:
        plan['plan'] = text
    for section in ('workout_plan', 'diet_plan', 'recommendations'):
        if section not in plan and ('plan' not in plan or section == 'recommendations'):
            plan[section] = 'This part was missing from the reply. Choose Regenerate to try again.'
    return plan

NUMBERS = {'age': (15, 100), 'weight': (30, 200), 'height': (100, 250), 'time': (15, 180)}
CHOICES = {
    'gender': ['male', 'female', 'other'],
    'fitness_level': ['beginner', 'intermediate', 'advanced'],
    'goal': ['weight_loss', 'muscle_gain', 'maintenance', 'endurance', 'general_fitness'],
    'equipment': ['none', 'basic', 'full_gym', 'home_gym'],
    'diet_preference': ['no_restriction', 'vegetarian', 'vegan', 'keto', 'gluten_free'],
    'budget': ['low', 'medium', 'high'],
}
DEFAULTS = {'time': '45', 'equipment': 'none', 'diet_preference': 'no_restriction', 'budget': 'low'}

def read_user_data(form):
    """Check what was sent. Raises ValueError with a message for the visitor."""
    data = {}
    for field, (low, high) in NUMBERS.items():
        value = str(form.get(field) or DEFAULTS.get(field, '')).strip()
        try:
            in_range = low <= float(value) <= high
        except ValueError:
            in_range = False
        if not in_range:
            raise ValueError(f'Please enter a {field} between {low} and {high}.')
        data[field] = value
    for field, choices in CHOICES.items():
        data[field] = form.get(field) or DEFAULTS.get(field)
        if data[field] not in choices:
            raise ValueError(f"Please choose your {field.replace('_', ' ')}.")
    for field in ('cultural_food', 'allergies'):
        data[field] = ' '.join(str(form.get(field) or '').split())[:200]
    return data

def take_a_turn():
    """Count one plan for this visitor. Returns False once today's plans are used up."""
    today = datetime.now(INDIA).date().isoformat()
    used = session.get('used', 0) if session.get('day') == today else 0
    if used >= PLANS_PER_DAY:
        return False
    session.update(day=today, used=used + 1)
    return True

LIMIT_MESSAGE = f'You have made {PLANS_PER_DAY} plans today, which is the limit for this demo. Please come back tomorrow.'

def generate_fitness_plan_async(user_data, cache_key, refresh=False):
    """Generate fitness plan in background thread"""
    try:
        # Check cache first
        cached_plan = None if refresh else get_cached_plan(cache_key)
        if cached_plan:
            return cached_plan
        
        if not app.config['GEMINI_API_KEY']:
            return {"error": "The AI is not connected yet. Please try again later."}
        
        # Generate prompt based on complexity
        prompt = f"""
        Create a personalized fitness plan for:
        - {user_data['age']}yo {user_data['gender']}, {user_data['weight']}kg, {user_data['height']}cm
        - Goal: {user_data['goal']}, Level: {user_data['fitness_level']}
        - Equipment: {user_data['equipment']}, Time: {user_data['time']}min/day
        - Diet: {user_data['diet_preference']}, Budget: {user_data['budget']}
        - Culture: {user_data['cultural_food'] or 'any'}, Allergies: {user_data['allergies'] or 'none'}
        
        Provide in this format:
        WORKOUT: [3-4 day weekly plan with exercises]
        DIET: [7-day meal plan with local ingredients]
        TIPS: [3-5 practical recommendations]
        
        Start each of the three parts on a new line with its heading in capitals: WORKOUT:, DIET: and TIPS:
        Use plain text without markdown, with one exercise, meal or tip per line.
        Keep it concise and practical.
        """
        
        client = genai.Client(
            api_key=app.config['GEMINI_API_KEY'],
            http_options=types.HttpOptions(timeout=90_000, retry_options=types.HttpRetryOptions(attempts=2)),
        )
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_level='low')),
        )
        if not response.text:
            raise ValueError('Gemini sent an empty reply')
        plan = parse_ai_response(response.text)
        
        # Cache the successful plan
        save_cached_plan(cache_key, plan)
        return plan
        
    except Exception as e:
        # The details are for the log, not the visitor
        app.logger.error('Could not generate a plan: %s', e)
        return {"error": "The AI could not make a plan just now. Please try again in a minute."}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/quick-plan', methods=['POST'])
def quick_plan():
    """Return immediate quick plan"""
    user_data = {
        'goal': request.form.get('goal'),
        'fitness_level': request.form.get('fitness_level')
    }
    quick_plan = generate_quick_plan(user_data)
    return jsonify(quick_plan)

@app.route('/generate-plan', methods=['GET'])
def generate_plan_page():
    # Opening or refreshing this address without the form
    return redirect(url_for('index'))

@app.route('/generate-plan', methods=['POST'])
def generate_plan():
    try:
        user_data = read_user_data(request.form)
    except ValueError as error:
        return render_template('result.html', plan={'error': str(error)}, user_data={}, cached=False), 400
    
    cache_key = get_cache_key(user_data)
    refresh = request.form.get('refresh') == '1'
    
    # Check cache first
    cached_plan = None if refresh else get_cached_plan(cache_key)
    if cached_plan:
        return render_template('result.html', plan=cached_plan, user_data=user_data, cached=True)
    
    if not take_a_turn():
        return render_template('result.html', plan={'error': LIMIT_MESSAGE}, user_data=user_data, cached=False), 429
    
    # Generate in current thread (for simplicity)
    # In production, you'd use Celery or background workers
    plan = generate_fitness_plan_async(user_data, cache_key, refresh)
    return render_template('result.html', plan=plan, user_data=user_data, cached=False)

@app.route('/api/generate-plan', methods=['POST'])
def api_generate_plan():
    """API endpoint for async generation"""
    try:
        user_data = read_user_data(request.get_json(silent=True) or {})
    except (ValueError, AttributeError) as error:
        return jsonify({'error': str(error)}), 400
    if not take_a_turn():
        return jsonify({'error': LIMIT_MESSAGE}), 429
    cache_key = get_cache_key(user_data)
    
    # Return quick plan immediately
    quick_plan = generate_quick_plan(user_data)
    
    if ON_VERCEL:
        # Vercel can stop a background thread once the reply is sent, so finish the work first
        generate_fitness_plan_async(user_data, cache_key)
    else:
        thread = threading.Thread(
            target=generate_fitness_plan_async,
            args=(user_data, cache_key)
        )
        thread.daemon = True
        thread.start()
    
    return jsonify({
        'status': 'generating',
        'quick_plan': quick_plan,
        'cache_key': cache_key
    })

@app.route('/api/check-plan/<cache_key>')
def check_plan(cache_key):
    """Check if plan is ready"""
    plan = get_cached_plan(cache_key)
    if plan:
        return jsonify({'status': 'ready', 'plan': plan})
    return jsonify({'status': 'generating'})

if __name__ == '__main__':
    app.run(debug=True)
