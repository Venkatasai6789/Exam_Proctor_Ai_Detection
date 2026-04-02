document.addEventListener('DOMContentLoaded', function() {
    const violationList = document.getElementById('violation-log');
    const integrityScore = document.getElementById('integrity-score');
    const integrityBar = document.getElementById('integrity-bar');
    const thresholdOverlay = document.getElementById('threshold-overlay');

    let processedViolations = new Set();

    function updateProctoring() {
        fetch('/get_violations')
            .then(response => response.json())
            .then(data => {
                // Update Integrity Meter
                const score = Math.max(0, 100 - data.total_marks);
                integrityScore.innerText = score + '%';
                integrityBar.style.width = score + '%';
                
                if (score < 70) integrityBar.className = 'progress-bar bg-warning';
                if (score < 50) integrityBar.className = 'progress-bar bg-danger';

                // Check for termination
                if (data.terminated) {
                    thresholdOverlay.style.display = 'flex';
                    setTimeout(() => {
                        window.location.href = '/examResult';
                    }, 5000);
                }

                // Update Violation Log
                data.violations.forEach(v => {
                    const uniqueKey = v.Name + v.Time;
                    if (!processedViolations.has(uniqueKey)) {
                        processedViolations.add(uniqueKey);
                        
                        const item = document.createElement('div');
                        item.className = 'violation-item p-2 mb-2 border-left-danger';
                        item.innerHTML = `
                            <strong>${getViolationIcon(v.Name)} ${v.Name}</strong>
                            <div class="small text-muted">${v.Time}</div>
                            <div class="badge badge-danger">-${v.Mark} pts</div>
                        `;
                        violationList.prepend(item); // Newest on top
                    }
                });
            })
            .catch(err => console.error('Error fetching violations:', err));
    }

    function getViolationIcon(name) {
        if (name.includes('Electronic')) return '📱';
        if (name.includes('Looking')) return '👀';
        if (name.includes('disappeared')) return '👤';
        if (name.includes('Noise')) return '🔊';
        if (name.includes('Test')) return '💻';
        if (name.includes('Shorcuts')) return '⌨️';
        return '🚨';
    }

    // Poll every 3 seconds
    setInterval(updateProctoring, 3000);
});
