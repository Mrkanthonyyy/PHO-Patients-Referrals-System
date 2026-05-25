// BMI Calculation
document.getElementById('height').addEventListener('input', calculateBMI);
document.getElementById('weight').addEventListener('input', calculateBMI);

function calculateBMI() {
    const height = parseFloat(document.getElementById('height').value) / 100; // convert cm to m
    const weight = parseFloat(document.getElementById('weight').value);
    
    if (height && weight) {
        const bmi = (weight / (height * height)).toFixed(1);
        document.getElementById('bmi').value = bmi;
    }
}

// File Upload Preview
document.getElementById('fileUpload').addEventListener('change', function(e) {
    const previewContainer = document.getElementById('filePreview');
    previewContainer.innerHTML = '';
    
    const files = e.target.files;
    if (files.length > 0) {
        for (let i = 0; i < files.length; i++) {
            const file = files[i];
            const fileItem = document.createElement('div');
            fileItem.classList.add('file-preview-item');
            
            const fileName = document.createElement('span');
            fileName.textContent = file.name;
            
            const removeBtn = document.createElement('button');
            removeBtn.type = 'button';
            removeBtn.classList.add('btn', 'btn-sm', 'btn-danger');
            removeBtn.innerHTML = '<i class="bi bi-x"></i>';
            removeBtn.onclick = function() {
                fileItem.remove();
            };
            
            fileItem.appendChild(fileName);
            fileItem.appendChild(removeBtn);
            previewContainer.appendChild(fileItem);
        }
    }
});

// Form submission
document.getElementById('referralForm').addEventListener('submit', async function(e) {
    e.preventDefault();
    
    const formData = new FormData(this);

    try {
        const response = await fetch("/referral", {
            method: "POST",
            body: formData
        });

        if (response.redirected) {
            window.location.href = response.url; // Flask redirect works
        } else {
            alert("Error submitting referral");
        }
    } catch (err) {
        alert("Network error: " + err);
    }
});