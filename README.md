# 🧠 AI Fitness & Diet Planner  
**Smart Personalized Workout & Nutrition Planning using Gemini AI**

A smart web application that generates **personalized workout routines and diet plans** using **Google Gemini AI**, tailored to individual preferences, cultural food habits, budget constraints, and available resources.

---

**Live demo:** https://fitness-planner-gaurav.vercel.app

Each visitor can make 5 plans a day.

![The planner form](docs/home.jpg)

---

## ✨ Key Highlights

- 🤖 **AI-powered personalization**
- 🥗 **Culturally adaptive diet plans**
- 💰 **Budget-conscious recommendations**
- ⏱️ **Time & resource optimized workouts**
- 📱 **Fully responsive & fast**

---

## 🎯 Personalization Features

- **AI-Powered Plans**  
  Uses Gemini AI to generate intelligent workout and diet plans.

- **Individual Consideration**  
  Plans are customized based on:
  - Age  
  - Gender  
  - Fitness level  
  - Health goals  
  - Personal preferences  

- **Cultural Adaptation**  
  Food recommendations respect:
  - Cultural food habits  
  - Vegetarian / non-vegetarian preferences  
  - Religious or personal dietary restrictions  

- **Budget-Friendly Planning**  
  Diet plans are created within user-defined budget limits using locally available ingredients.

---

## 💪 Workout Planning Features

- 🏋️ Personalized exercise routines  
- 🏠 Equipment-based plans:
  - Home workouts  
  - Gym workouts  
  - No-equipment workouts  
- ⏳ Time-optimized sessions:
  - 15 to 180 minutes  
- 📈 Progressive difficulty levels  
- ✅ Exercise tracking & completion markers  

---

## 🍎 Diet Planning Features

- 📅 7-day personalized meal plans  
- 🌍 Cultural food preference integration  
- ⚠️ Allergy & dietary restriction handling  
- 💸 Budget-conscious ingredient selection  
- 📖 Recipe suggestions with basic nutritional insights  

---

## 🚀 Performance & UX Optimizations

- ⚡ **Smart Caching**  
  Previously generated plans are cached for faster access.

- 👀 **Quick Preview Mode**  
  Users instantly receive a basic plan while detailed AI responses are generated.

- 🔄 **Asynchronous Processing**  
  Background AI generation with real-time UI updates.

- 📱 **Responsive Design**  
  Seamless experience across mobile, tablet, and desktop devices.

---

## 🛠️ Tech Stack

### Backend
- 🐍 **Python**
- 🌐 **Flask** – Lightweight web framework
- 🤖 **Google Gemini AI** – Intelligent plan generation
- ⚡ **Caching System** – Performance optimization
- 🔌 **RESTful API architecture**

### Frontend
- 🧱 **HTML5** with **Jinja2** templating
- 🎨 **Bootstrap 5** for responsive UI
- ✨ **Custom CSS** with modern animations
- ⚙️ **Vanilla JavaScript** for interactivity

---

## ⚙️ Run It Locally

1. Install the requirements:
   ```bash
   cd fitness-planner
   pip install -r requirements.txt
   ```
2. Get your own key from [Google AI Studio](https://aistudio.google.com/apikey), then copy the example file and put the key in it:
   ```bash
   cp .env.example .env
   ```
3. Start the app:
   ```bash
   python app.py
   ```

Never commit `.env`. It is ignored by Git.

---

## 📌 Use Cases

- Beginners starting a fitness journey  
- Students or professionals with limited budgets  
- Users with cultural or dietary restrictions  
- Home workout enthusiasts  
- Time-constrained individuals  

---

## 🔮 Future Enhancements

- 📊 Progress analytics dashboard  
- 🔔 Workout & meal reminders  
- 📱 Mobile app version  
- 🧠 User feedback-based AI refinement  
- 🥑 Advanced nutrition breakdown  
