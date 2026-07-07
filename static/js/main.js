// Display flash messages logic
document.addEventListener('DOMContentLoaded', () => {
    const toasts = document.querySelectorAll('.toast');
    toasts.forEach((toast, index) => {
        setTimeout(() => {
            toast.classList.remove('translate-x-full', 'opacity-0');
        }, 100 * index);
        
        // Auto hide after 4 seconds
        setTimeout(() => {
            toast.classList.add('translate-x-full', 'opacity-0');
            setTimeout(() => toast.remove(), 300);
        }, 4000 + (100 * index));
    });
});

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast bg-glass backdrop-blur-md border border-glassBorder px-6 py-4 rounded-xl shadow-lg flex items-center gap-3 transform transition-all duration-300 translate-x-full opacity-0`;
    
    let iconClass = 'fa-info-circle text-blue-400';
    if(type === 'success') iconClass = 'fa-check-circle text-green-400';
    if(type === 'error') iconClass = 'fa-circle-exclamation text-red-400';
    
    toast.innerHTML = `<i class="fa-solid ${iconClass} text-xl"></i><p class="font-medium text-white">${message}</p>`;
    container.appendChild(toast);
    
    setTimeout(() => toast.classList.remove('translate-x-full', 'opacity-0'), 10);
    setTimeout(() => {
        toast.classList.add('translate-x-full', 'opacity-0');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

function showLoader(action) {
    const loader = document.getElementById('loading-overlay');
    const text = document.getElementById('loading-text');
    const subtext = document.getElementById('loading-subtext');
    
    if (action === 'sort') {
        text.innerText = 'Sorting Files...';
        subtext.innerText = 'Creating neural pathways & categorizing.';
    } else if (action === 'remove_duplicates') {
        text.innerText = 'Detecting Clones...';
        subtext.innerText = 'Running deep byte-level crypto-hashes.';
    } else if (action === 'ai_process') {
        text.innerText = 'AI Vision Active...';
        subtext.innerText = 'Scanning pixels & inferring semantics.';
    } else if (action === 'remove_empty_folders') {
        text.innerText = 'Cleaning Up...';
        subtext.innerText = 'Scanning for and removing empty directories.';
    } else if (action === 'desort') {
        text.innerText = 'Reversing Time...';
        subtext.innerText = 'Restoring original folder topology.';
    }

    loader.classList.remove('hidden');
    // slight delay for transition
    setTimeout(() => {
        loader.classList.remove('opacity-0', 'pointer-events-none');
    }, 10);
}

function hideLoader() {
    const loader = document.getElementById('loading-overlay');
    loader.classList.add('opacity-0', 'pointer-events-none');
    setTimeout(() => {
        loader.classList.add('hidden');
    }, 300);
}

function openModeModal() {
    const modal = document.getElementById('mode-modal');
    modal.classList.remove('hidden');
    setTimeout(() => {
        modal.classList.remove('opacity-0', 'pointer-events-none');
        modal.querySelector('.glass-card').classList.remove('scale-95');
    }, 10);
}

function closeModeModal() {
    const modal = document.getElementById('mode-modal');
    modal.classList.add('opacity-0', 'pointer-events-none');
    modal.querySelector('.glass-card').classList.add('scale-95');
    setTimeout(() => modal.classList.add('hidden'), 300);
}

function openDesortModal() {
    const modal = document.getElementById('desort-modal');
    modal.classList.remove('hidden');
    setTimeout(() => {
        modal.classList.remove('opacity-0', 'pointer-events-none');
        modal.querySelector('.glass-card').classList.remove('scale-95');
    }, 10);
}

function closeDesortModal() {
    const modal = document.getElementById('desort-modal');
    modal.classList.add('opacity-0', 'pointer-events-none');
    modal.querySelector('.glass-card').classList.add('scale-95');
    setTimeout(() => modal.classList.add('hidden'), 300);
}

function confirmDesortPrompt() {
    closeDesortModal();
    executeDesort();
}

function forceSort() {
    closeDesortModal();
    const targetPath = document.getElementById('targetPath');
    const pathValue = targetPath.value.trim();
    showLoader('sort');
    executeFinalAction('sort', pathValue);
}

function openAiUndoModal() {
    const modal = document.getElementById('ai-undo-modal');
    modal.classList.remove('hidden');
    setTimeout(() => {
        modal.classList.remove('opacity-0', 'pointer-events-none');
        modal.querySelector('.glass-card').classList.remove('scale-95');
    }, 10);
}

function closeAiUndoModal() {
    const modal = document.getElementById('ai-undo-modal');
    modal.classList.add('opacity-0', 'pointer-events-none');
    modal.querySelector('.glass-card').classList.add('scale-95');
    setTimeout(() => modal.classList.add('hidden'), 300);
}

async function confirmAiUndoPrompt() {
    closeAiUndoModal();
    const targetPath = document.getElementById('targetPath');
    const pathValue = targetPath.value.trim();
    showLoader('desort');
    try {
        const response = await fetch('/undo_ai_rename', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder_path: pathValue })
        });
        const data = await response.json();
        hideLoader();
        if (response.ok) {
            showToast(data.message, 'success');
        } else {
            showToast(data.error || 'Failed to undo AI renames.', 'error');
        }
    } catch(e) {
        hideLoader();
        showToast('Server connection failed.', 'error');
    }
}

function forceAiProcess() {
    closeAiUndoModal();
    const targetPath = document.getElementById('targetPath');
    const pathValue = targetPath.value.trim();
    showLoader('ai_process');
    executeFinalAction('ai_process', pathValue);
}

async function confirmAction(mode) {
    const targetPath = document.getElementById('targetPath');
    const pathValue = targetPath.value.trim();
    
    closeModeModal();
    
    if (mode === 'permanent' && !confirm("CRITICAL: This will permanently erase duplicate files. Proceed?")) return;
    
    if (mode === 'restore') {
        showLoader('desort');
        try {
            const response = await fetch('/restore_duplicates', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ folder_path: pathValue })
            });
            const data = await response.json();
            hideLoader();
            if (response.ok) {
                showToast(data.message, 'success');
            } else {
                showToast(data.error, 'error');
            }
        } catch (e) {
            hideLoader();
            showToast('Server connection failed.', 'error');
        }
        return;
    }

    showLoader('remove_duplicates');
    executeFinalAction('remove_duplicates', pathValue, mode);
}

async function executeAction(action) {
    const targetPath = document.getElementById('targetPath');
    if (!targetPath) return; 
    
    const pathValue = targetPath.value.trim();
    if (!pathValue) {
        showToast('Please enter a target directory path.', 'error');
        return;
    }
    
    if (action === 'remove_duplicates') {
        openModeModal();
        return;
    }

    if (action === 'sort') {
        try {
            const checkRes = await fetch('/check_sorted', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ folder_path: pathValue })
            });
            const checkData = await checkRes.json();
            if (checkData.is_sorted) {
                openDesortModal();
                return;
            }
        } catch(e) {
            console.error('Error checking if sorted:', e);
        }
    }

    if (action === 'ai_process') {
        try {
            const checkRes = await fetch('/check_ai_renamed', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ folder_path: pathValue })
            });
            const checkData = await checkRes.json();
            if (checkData.already_named) {
                openAiUndoModal();
                return;
            }
        } catch(e) {
            console.error('Error checking if AI named:', e);
        }
    }

    showLoader(action);
    executeFinalAction(action, pathValue);
}

async function executeFinalAction(action, pathValue, mode = 'temporary') {
    try {
        const response = await fetch(`/${action}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ 
                folder_path: pathValue,
                mode: mode
            })
        });
        
        const data = await response.json();
        hideLoader();
        
        if (response.ok) {
            if (data.job_id) {
                window.location.href = `/results?job_id=${data.job_id}`;
            } else {
                showToast(data.message || 'Action completed successfully.', 'success');
            }
        } else {
            showToast(data.error || 'Got an error executing action.', 'error');
        }
    } catch (e) {
        hideLoader();
        showToast('Server connection failed.', 'error');
    }
}

async function executeDesort() {
    const targetPath = document.getElementById('targetPath');
    const pathValue = targetPath ? targetPath.value.trim() : '';
    
    showLoader('desort');
    try {
        const response = await fetch('/desort', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ 
                folder_path: pathValue 
            })
        });
        
        const data = await response.json();
        hideLoader();
        
        if (response.ok) {
            showToast(data.message, 'success');
        } else {
            showToast(data.error || 'Failed to undo.', 'error');
        }
    } catch (e) {
        hideLoader();
        showToast('Server connection failed.', 'error');
    }
}
