document.addEventListener('DOMContentLoaded', () => {
    const dropZone = document.getElementById('drop-zone');
    const analyzeBtn = document.getElementById('analyze-btn');
    const loadingState = document.getElementById('loading-state');
    const resultState = document.getElementById('result-state');
    const statusMessage = document.getElementById('status-message');

    // Input elements
    const textInput = document.getElementById('text-input');
    const fileInput = document.getElementById('file-input');

    // Only proceed if we are on a detector page
    if (!dropZone) return;

    let selectedFile = null;

    // Drag & Drop Handlers
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, highlight, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, unhighlight, false);
    });

    function highlight(e) {
        dropZone.classList.add('dragover');
    }

    function unhighlight(e) {
        dropZone.classList.remove('dragover');
    }

    dropZone.addEventListener('drop', handleDrop, false);

    function handleDrop(e) {
        const dt = e.dataTransfer;
        const files = dt.files;
        handleFiles(files);
    }

    if (fileInput) {
        fileInput.addEventListener('change', function () {
            handleFiles(this.files);
        });
    }

    function handleFiles(files) {
        if (files.length > 0) {
            selectedFile = files[0];
            updateFilePreview(selectedFile);
            analyzeBtn.disabled = false;
        }
    }

    function updateFilePreview(file) {
        const previewContainer = document.getElementById('file-preview-container');
        const nameDisplay = document.getElementById('file-name');
        const uploadArea = document.querySelector('.upload-area');
        const thumb = document.getElementById('preview-thumb');

        if (previewContainer && nameDisplay && uploadArea) {
            nameDisplay.textContent = file.name;
            previewContainer.style.display = 'flex';
            uploadArea.style.display = 'none';

            // Reset thumb
            if (thumb) {
                thumb.style.display = 'none';
                thumb.src = '';

                // Image Preview
                if (file.type.startsWith('image/')) {
                    const reader = new FileReader();
                    reader.onload = (e) => {
                        thumb.src = e.target.result;
                        thumb.style.display = 'block';
                    };
                    reader.readAsDataURL(file);
                }
                // Video Preview (Thumbnail)
                else if (file.type.startsWith('video/')) {
                    const video = document.createElement('video');
                    video.preload = 'metadata';
                    video.onloadedmetadata = () => {
                        video.currentTime = 1;
                    };
                    video.onseeked = () => {
                        const canvas = document.createElement('canvas');
                        canvas.width = video.videoWidth;
                        canvas.height = video.videoHeight;
                        const ctx = canvas.getContext('2d');
                        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
                        thumb.src = canvas.toDataURL('image/jpeg');
                        thumb.style.display = 'block';
                    };
                    video.onerror = () => { console.log("Video preview failed"); };
                    video.src = URL.createObjectURL(file);
                }
            }
        }
    }

    // Text Input Handler
    if (textInput) {
        textInput.addEventListener('input', () => {
            analyzeBtn.disabled = textInput.value.trim().length === 0;
            // Reset button if text changes? Optional, but user asked for Remove button specifically.
        });
    }

    // Remove File Handler
    const removeBtn = document.getElementById('remove-file');
    if (removeBtn) {
        removeBtn.addEventListener('click', () => {
            selectedFile = null;
            document.getElementById('file-preview-container').style.display = 'none';
            document.querySelector('.upload-area').style.display = 'flex';
            fileInput.value = '';

            // Reset Analyze Button
            analyzeBtn.disabled = true;
            analyzeBtn.textContent = "AI DETECTOR";
            analyzeBtn.classList.remove('btn-ai-red', 'btn-ai-green');

            // Reset Score in Navbar
            const scoreText = document.getElementById('nav-score');
            if (scoreText) scoreText.innerHTML = `<i class="fa-solid fa-shield-halved"></i> AI Score: 0%`;

            const scoreBox = document.getElementById('score-container');
            if (scoreBox) scoreBox.classList.remove('ai-score-red', 'ai-score-green');

            // Hide result card
            resultState.style.display = 'none';
            document.getElementById('confidence-score').textContent = '0';
        });
    }

    // Analyze Button Handler
    analyzeBtn.addEventListener('click', async () => {
        // Reset UI
        analyzeBtn.disabled = true;
        analyzeBtn.classList.remove('btn-ai-red', 'btn-ai-green');
        analyzeBtn.textContent = "AI DETECTOR"; // Or original text

        loadingState.style.display = 'flex';
        resultState.style.display = 'none';

        // Dynamic Status Messages
        const messages = ["Analyzing content...", "Detecting AI patterns...", "Finalizing results..."];
        let msgIndex = 0;
        const msgInterval = setInterval(() => {
            statusMessage.textContent = messages[msgIndex];
            msgIndex = (msgIndex + 1) % messages.length;
        }, 800);

        try {
            const formData = new FormData();
            formData.append('type', typeof DETECTOR_TYPE !== 'undefined' ? DETECTOR_TYPE : 'Unknown');

            if (selectedFile) {
                formData.append('file', selectedFile);
            } else if (textInput) {
                formData.append('text', textInput.value);
            }

            const response = await fetch('/api/analyze', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            clearInterval(msgInterval);
            loadingState.style.display = 'none';
            showResult(result);

        } catch (error) {
            console.error('Error:', error);
            clearInterval(msgInterval);
            loadingState.style.display = 'none';
            statusMessage.textContent = "An error occurred. Please try again.";
        }
    });

    function showResult(result) {
        resultState.style.display = 'block';
        analyzeBtn.disabled = false;

        // Button Animation
        analyzeBtn.classList.remove('btn-ai-red', 'btn-ai-green');
        if (result.is_ai) {
            analyzeBtn.classList.add('btn-ai-red');
            analyzeBtn.textContent = "AI DETECTED";
        } else {
            analyzeBtn.classList.add('btn-ai-green');
            analyzeBtn.textContent = "REAL CONTENT";
        }

        const scoreBox = document.getElementById('score-container');
        const scoreText = document.getElementById('nav-score');

        if (scoreText) scoreText.innerHTML = `<i class="fa-solid fa-shield-halved"></i> AI Score: ${result.confidence}%`;

        if (scoreBox) {
            // Remove previous classes
            scoreBox.classList.remove('ai-score-red', 'ai-score-green');

            if (result.is_ai) {
                scoreBox.classList.add('ai-score-red');
            } else {
                scoreBox.classList.add('ai-score-green');
            }
        }

        const resultTitle = document.getElementById('result-title');
        const resultDesc = document.getElementById('result-desc');
        const resultIcon = document.getElementById('result-icon');
        const resultCard = document.getElementById('result-state');

        if (result.is_ai) {
            resultTitle.textContent = "AI-Generated Content Detected";
            resultDesc.textContent = result.message || "This content may violate privacy if shared.";
            resultIcon.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i>';
            resultCard.className = 'result-card ai-detected';
        } else {
            resultTitle.textContent = "Content Appears Authentic";
            resultDesc.textContent = result.message || "No AI-generated patterns detected.";
            resultIcon.innerHTML = '<i class="fa-solid fa-circle-check"></i>';
            resultCard.className = 'result-card real-content';
        }

        document.getElementById('confidence-score').textContent = result.confidence;

        // Show Humanize Button if AI Text
        const humanizeSection = document.getElementById('humanizer-section');
        const humanizeBtn = document.getElementById('humanize-btn');

        if (humanizeSection) {
            if (result.is_ai && typeof DETECTOR_TYPE !== 'undefined' && DETECTOR_TYPE === 'Text') {
                humanizeSection.style.display = 'block';
                document.getElementById('humanizer-result').style.display = 'none';
            } else {
                humanizeSection.style.display = 'none';
            }
        }
    }

    // Humanizer removed

    // Copy Logic
    const copyBtn = document.getElementById('copy-btn');
    if (copyBtn) {
        copyBtn.addEventListener('click', () => {
            const outputText = document.getElementById('humanized-text');
            outputText.select();
            document.execCommand('copy');

            // Visual feedback
            const originalIcon = copyBtn.innerHTML;
            copyBtn.innerHTML = '<i class="fa-solid fa-check"></i>';
            setTimeout(() => {
                copyBtn.innerHTML = originalIcon;
            }, 2000);
        });
    }
});
