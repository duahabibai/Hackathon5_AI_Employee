document.getElementById('supportForm').addEventListener('submit', async function(event) {
    event.preventDefault();

    const form = event.target;
    const submitBtn = document.getElementById('submitBtn');
    const responseArea = document.getElementById('responseArea');
    const responseText = document.getElementById('responseText');

    // Disable button and show loading state
    submitBtn.disabled = true;
    submitBtn.textContent = 'Submitting...';

    const formData = {
        customer_email: form.email.value,
        customer_phone: form.phone.value || null,
        channel: 'web_form',
        subject: form.subject.value,
        message: form.message.value,
        priority: form.priority.value || 'medium'
    };

    try {
        const response = await fetch('/create_ticket', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(formData)
        });

        const data = await response.json();

        if (response.ok) {
            // Show success message
            responseText.textContent = `Ticket #${data.ticket_id} has been created successfully. We'll get back to you shortly!`;
            form.reset();
            responseArea.classList.remove('hidden');
        } else {
            // Handle error
            alert('Failed to submit ticket: ' + (data.error || 'Unknown error'));
        }
    } catch (error) {
        console.error('Error:', error);
        alert('An error occurred. Please try again later.');
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Submit Ticket';
    }
});

document.getElementById('newTicketBtn').addEventListener('click', function() {
    document.getElementById('responseArea').classList.add('hidden');
    document.getElementById('supportForm').reset();
});