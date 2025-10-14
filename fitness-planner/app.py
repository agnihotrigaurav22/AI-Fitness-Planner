from flask import Flask, render_template, request, jsonify, Response
import google.generativeai as genai
import json
import re
import time
import threading
from config import Config
import hashlib
import pickle
import os

app = Flask(__name__)
app.config.from_object(Config)

# Configure Gemini AI
genai.configure(api_key=app.config['GEMINI_API_KEY'])

# Simple cache implementation
CACHE_DIR = 'cache'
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

def parse_ai_response(text):
    """Parse AI response into structured format"""
    structured_response = {
        'workout_plan': {},
        'diet_plan': {},
        'recommendations': {},
        'generated_at': time.strftime('%Y-%m-%d %H:%M:%S')
    }
    
    # Try to extract JSON if present
    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    if json_match:
        try:
            json_data = json.loads(json_match.group())
            if isinstance(json_data, dict):
                return {**structured_response, **json_data}
        except:
            pass
    
    # If no JSON, structure the text response
    if 'WORKOUT' in text.upper():
        workout_part = text.split('DIET')[0] if 'DIET' in text.upper() else text
        structured_response['workout_plan'] = workout_part.replace('WORKOUT PLAN:', '').strip()
    
    if 'DIET' in text.upper():
        diet_part = text.split('RECOMMENDATIONS')[0] if 'RECOMMENDATIONS' in text.upper() else text
        diet_part = diet_part.split('DIET')[-1] if 'DIET' in text.upper() else diet_part
        structured_response['diet_plan'] = diet_part.replace('DIET PLAN:', '').strip()
    
    if 'RECOMMENDATIONS' in text.upper():
        rec_part = text.split('RECOMMENDATIONS')[-1]
        structured_response['recommendations'] = rec_part.replace('RECOMMENDATIONS:', '').strip()
    
    if not structured_response['workout_plan'] and not structured_response['diet_plan']:
        structured_response['plan'] = text
    
    return structured_response

def generate_fitness_plan_async(user_data, cache_key):
    """Generate fitness plan in background thread"""
    try:
        # Check cache first
        cached_plan = get_cached_plan(cache_key)
        if cached_plan:
            return cached_plan
        
        # Generate prompt based on complexity
        prompt = f"""
        Create a personalized fitness plan for:
        - {user_data['age']}yo {user_data['gender']}, {user_data['weight']}kg, {user_data['height']}cm
        - Goal: {user_data['goal']}, Level: {user_data['fitness_level']}
        - Equipment: {user_data['equipment']}, Time: {user_data['time']}min/day
        - Diet: {user_data['diet_preference']}, Budget: {user_data['budget']}
        - Culture: {user_data['cultural_food']}, Allergies: {user_data['allergies']}
        
        Provide in this format:
        WORKOUT: [3-4 day weekly plan with exercises]
        DIET: [7-day meal plan with local ingredients]
        TIPS: [3-5 practical recommendations]
        
        Keep it concise and practical.
        """
        
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content(prompt)
        plan = parse_ai_response(response.text)
        
        # Cache the successful plan
        save_cached_plan(cache_key, plan)
        return plan
        
    except Exception as e:
        return {"error": f"Failed to generate plan: {str(e)}"}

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

@app.route('/generate-plan', methods=['POST'])
def generate_plan():
    try:
        user_data = {
            'age': request.form.get('age'),
            'gender': request.form.get('gender'),
            'weight': request.form.get('weight'),
            'height': request.form.get('height'),
            'fitness_level': request.form.get('fitness_level'),
            'goal': request.form.get('goal'),
            'equipment': request.form.get('equipment'),
            'time': request.form.get('time'),
            'diet_preference': request.form.get('diet_preference'),
            'budget': request.form.get('budget'),
            'cultural_food': request.form.get('cultural_food'),
            'allergies': request.form.get('allergies')
        }
        
        # Validate required fields
        required_fields = ['age', 'gender', 'weight', 'height', 'goal']
        for field in required_fields:
            if not user_data[field]:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        cache_key = get_cache_key(user_data)
        
        # Check cache first
        cached_plan = get_cached_plan(cache_key)
        if cached_plan:
            return render_template('result.html', plan=cached_plan, user_data=user_data, cached=True)
        
        # Generate in current thread (for simplicity)
        # In production, you'd use Celery or background workers
        plan = generate_fitness_plan_async(user_data, cache_key)
        
        return render_template('result.html', plan=plan, user_data=user_data, cached=False)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-plan', methods=['POST'])
def api_generate_plan():
    """API endpoint for async generation"""
    user_data = request.get_json()
    cache_key = get_cache_key(user_data)
    
    # Return quick plan immediately
    quick_plan = generate_quick_plan(user_data)
    
    # Start background generation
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