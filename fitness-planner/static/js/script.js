// Enhanced functionality with loading states and progress tracking

let currentCacheKey = null;

// Save plan functionality
function savePlan() {
    const panes = document.querySelectorAll('.tab-pane');
    if (!panes.length) {
        showAlert('There is no plan to save yet.', 'warning');
        return;
    }
    // All three tabs, not only the open one
    const planContent = Array.from(panes).map(pane => {
        const title = document.querySelector(`[data-bs-target="#${pane.id}"]`).textContent.trim();
        const copy = pane.cloneNode(true);
        copy.querySelectorAll('br').forEach(br => br.replaceWith('\n'));
        return title.toUpperCase() + '\n\n' + copy.textContent.trim();
    }).join('\n\n\n');
    const blob = new Blob([planContent], { type: 'text/plain' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `fitness-plan-${new Date().toISOString().split('T')[0]}.txt`;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
    
    showAlert('Plan downloaded successfully!', 'success');
}

// Refresh plan
function refreshPlan() {
    showAlert('Regenerating your plan...', 'info');
    // Sends the same details again and asks for a new plan instead of the saved one
    document.getElementById('regenerateForm').submit();
}

// Async plan generation
async function generatePlanAsync(userData) {
    try {
        showAlert('Starting to generate your personalized plan...', 'info');
        
        // Show quick plan immediately
        const quickResponse = await fetch('/quick-plan', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: new URLSearchParams(userData)
        });
        
        const quickPlan = await quickResponse.json();
        displayQuickPlan(quickPlan);
        
        // Start async generation
        const response = await fetch('/api/generate-plan', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(userData)
        });
        
        const result = await response.json();
        currentCacheKey = result.cache_key;
        
        // Poll for completion
        pollForPlan();
        
    } catch (error) {
        console.error('Error generating plan:', error);
        showAlert('Error generating plan. Please try again.', 'error');
    }
}

function displayQuickPlan(quickPlan) {
    const workoutTab = document.querySelector('#workout');
    if (workoutTab) {
        workoutTab.innerHTML = `
            <div class="alert alert-info">
                <h5><i class="fas fa-bolt"></i> Quick Preview</h5>
                <p><strong>Workout:</strong> ${quickPlan.quick_plan.workout}</p>
                <p><strong>Diet:</strong> ${quickPlan.quick_plan.diet}</p>
                <div class="progress mt-2">
                    <div class="progress-bar progress-bar-striped progress-bar-animated" style="width: 100%"></div>
                </div>
                <small class="text-muted">Generating detailed plan...</small>
            </div>
        `;
    }
}

async function pollForPlan() {
    if (!currentCacheKey) return;
    
    try {
        const response = await fetch(`/api/check-plan/${currentCacheKey}`);
        const result = await response.json();
        
        if (result.status === 'ready') {
            showAlert('Detailed plan generated successfully!', 'success');
            // Update the page with new plan
            setTimeout(() => {
                window.location.reload();
            }, 1500);
        } else {
            // Continue polling
            setTimeout(pollForPlan, 3000);
        }
    } catch (error) {
        console.error('Error polling for plan:', error);
    }
}

// Enhanced form submission with progress
document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('fitnessForm');
    
    if (form) {
        form.addEventListener('submit', function(e) {
            const submitBtn = form.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerHTML;
            
            submitBtn.innerHTML = `
                <div class="spinner-border spinner-border-sm" role="status">
                    <span class="visually-hidden">Loading...</span>
                </div>
                Generating Plan...
            `;
            submitBtn.disabled = true;
            
            // Add slight delay to show loading state
            setTimeout(() => {
                // Form will submit normally
            }, 500);
        });
    }
    
    // Add real-time validation
    const inputs = !form ? [] : form.querySelectorAll('input[required], select[required]');
    inputs.forEach(input => {
        input.addEventListener('change', function() {
            if (this.value.trim()) {
                this.classList.remove('is-invalid');
                this.classList.add('is-valid');
            } else {
                this.classList.remove('is-valid');
                this.classList.add('is-invalid');
            }
        });
    });
    
    // Setup exercise completion tracking
    setupExerciseCompletion();
});

// Enhanced alert system
function showAlert(message, type) {
    // Remove existing alerts
    const existingAlerts = document.querySelectorAll('.alert-position-fixed');
    existingAlerts.forEach(alert => alert.remove());
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type === 'error' ? 'danger' : type} alert-dismissible fade show alert-position-fixed`;
    alertDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        min-width: 300px;
        max-width: 500px;
    `;
    
    const icons = {
        'success': 'fa-check-circle',
        'error': 'fa-exclamation-triangle',
        'info': 'fa-info-circle',
        'warning': 'fa-exclamation-circle'
    };
    
    alertDiv.innerHTML = `
        <div class="d-flex align-items-center">
            <i class="fas ${icons[type] || 'fa-info-circle'} me-2"></i>
            <div class="flex-grow-1">${message}</div>
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        </div>
    `;
    
    document.body.appendChild(alertDiv);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 5000);
}

// Exercise completion tracking
function setupExerciseCompletion() {
    const exerciseItems = document.querySelectorAll('.exercise-item');
    exerciseItems.forEach(item => {
        item.style.cursor = 'pointer';
        item.addEventListener('click', function() {
            this.classList.toggle('completed');
            if (this.classList.contains('completed')) {
                this.style.textDecoration = 'line-through';
                this.style.opacity = '0.6';
                // Save completion state
                saveCompletionState(this.dataset.exerciseId, true);
            } else {
                this.style.textDecoration = 'none';
                this.style.opacity = '1';
                saveCompletionState(this.dataset.exerciseId, false);
            }
        });
    });
}

function saveCompletionState(exerciseId, completed) {
    const completionData = JSON.parse(localStorage.getItem('exerciseCompletion') || '{}');
    completionData[exerciseId] = completed;
    localStorage.setItem('exerciseCompletion', JSON.stringify(completionData));
}

// Load completion states
function loadCompletionStates() {
    const completionData = JSON.parse(localStorage.getItem('exerciseCompletion') || '{}');
    Object.keys(completionData).forEach(exerciseId => {
        const element = document.querySelector(`[data-exercise-id="${exerciseId}"]`);
        if (element && completionData[exerciseId]) {
            element.classList.add('completed');
            element.style.textDecoration = 'line-through';
            element.style.opacity = '0.6';
        }
    });
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', function() {
    loadCompletionStates();
    
    // Add smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
});