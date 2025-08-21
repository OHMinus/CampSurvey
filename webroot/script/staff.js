document.addEventListener('DOMContentLoaded', function () {
    const sendMailBtn = document.getElementById('send-mail-btn');
    const sendMailForm = document.getElementById('send-mail-form');
    const progressContainer = document.getElementById('progress-container');
    const progressBarInner = document.getElementById('progress-bar-inner');
    const progressStatus = document.getElementById('progress-status');
    const flashMessages = document.getElementById('flash-messages');

    sendMailBtn.addEventListener('click', function () {
        if (!confirm('全ての対象者にリマインドメールを送信します。よろしいですか？')) {
            return;
        }

        sendMailBtn.disabled = true;
        progressContainer.style.display = 'block';
        progressBarInner.style.width = '0%';
        progressBarInner.textContent = '0%';
        progressStatus.textContent = '送信処理を開始しています...';
        flashMessages.innerHTML = ''; // Clear previous messages

        const formData = new FormData(sendMailForm);
        const csrfToken = formData.get('csrf_token');

        fetch("/staff/send_mail", {
            method: 'POST',
            body: new URLSearchParams(formData),
            headers: {
                'X-CSRFToken': csrfToken
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.task_id) {
                pollProgress(data.task_id);
            } else {
                showError('タスクの開始に失敗しました。');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            showError('エラーが発生しました。詳細はコンソールを確認してください。');
        });
    });

    function pollProgress(taskId) {
        const interval = setInterval(function () {
            fetch(`/staff/mail_progress/${taskId}`)
                .then(response => response.json())
                .then(data => {
                    if (!data) return;

                    const total = data.total || 0;
                    const progress = data.progress || 0;
                    const success = data.success || 0;
                    const failure = data.failure || 0;
                    const percentage = total > 0 ? Math.round((progress / total) * 100) : 0;

                    progressBarInner.style.width = percentage + '%';
                    progressBarInner.textContent = percentage + '%';
                    progressStatus.textContent = `送信中... ${progress} / ${total} (成功: ${success}, 失敗: ${failure})`;

                    if (data.status === 'completed' || data.status === 'failed') {
                        clearInterval(interval);
                        sendMailBtn.disabled = false;
                        let finalMessage = `処理完了。 全${total}件中、成功: ${success}件, 失敗: ${failure}件`;
                        if (data.status === 'failed') {
                            finalMessage = `処理が失敗しました。エラー: ${data.error || '不明'}`;
                            showError(finalMessage);
                        } else {
                            showSuccess(finalMessage);
                        }
                        progressStatus.textContent = finalMessage;
                    }
                })
                .catch(error => {
                    clearInterval(interval);
                    console.error('Error polling progress:', error);
                    showError('進捗の取得中にエラーが発生しました。');
                    sendMailBtn.disabled = false;
                });
        }, 2000);
    }

    function showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'flash-message flash-error';
        errorDiv.textContent = message;
        flashMessages.appendChild(errorDiv);
    }

    function showSuccess(message) {
        const successDiv = document.createElement('div');
        successDiv.className = 'flash-message flash-success';
        successDiv.textContent = message;
        flashMessages.appendChild(successDiv);
    }
});
