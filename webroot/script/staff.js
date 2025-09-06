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

    // --- Remand Mail Sending ---
    const sendRemandMailBtn = document.getElementById('send-remand-mail-btn');
    const sendRemandMailForm = document.getElementById('send-remand-mail-form');

    if (sendRemandMailBtn) {
        sendRemandMailBtn.addEventListener('click', function () {
            if (!confirm('コメントのある申込書に差し戻しメールを送信します。よろしいですか？')) {
                return;
            }

            // Disable all buttons to prevent concurrent actions
            Able(true);


            progressContainer.style.display = 'block';
            progressBarInner.style.width = '0%';
            progressBarInner.textContent = '0%';
            progressStatus.textContent = '送信処理を開始しています...';
            flashMessages.innerHTML = ''; // Clear previous messages

            const formData = new FormData(sendRemandMailForm);
            const csrfToken = formData.get('csrf_token');

            fetch("/staff/send_remand_mail", {
                method: 'POST',
                body: new URLSearchParams(formData),
                headers: {
                    'X-CSRFToken': csrfToken
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.task_id) {
                    pollRemandMailProgress(data.task_id);
                } else {
                    showError(data.error || 'タスクの開始に失敗しました。');
                    Able(false);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showError('エラーが発生しました。詳細はコンソールを確認してください。');
                Able(false);
            });
        });
    }

    
    // --- Application Check All ---
    const allCheckBtn = document.getElementById('all-check-btn');
    if (allCheckBtn) {
        allCheckBtn.addEventListener('click', function () {
            if (!confirm('未処理の申込書を確認し、条件に合うものについてメールを送信します。よろしいですか？')) {
                return;
            }
            // Disable all buttons to prevent concurrent actions
            Able(true);

            progressContainer.style.display = 'block';
            progressBarInner.style.width = '0%';
            progressBarInner.textContent = '0%';
            progressStatus.textContent = '確認処理を開始しています...';
            flashMessages.innerHTML = ''; // Clear previous messages

            const formData = new FormData(allCheckForm);
            const csrfToken = formData.get('csrf_token');
          
            fetch("/staff/application/form/checkAll", {
                method: 'GET'
            })
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                if (data.task_id) {
                    // Use the correct polling function for application-related tasks
                    pollApplicationProgress(data.task_id);
                } else {
                    showError(data.error || 'タスクの開始に失敗しました。');
                    Able(false);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showError('エラーが発生しました。詳細はコンソールを確認してください。');
                Able(false);
            });
        });
    }

    function pollRemandMailProgress(taskId) {
        const interval = setInterval(function () {
            fetch(`/staff/remand_mail_progress/${taskId}`)
                .then(response => response.json())
                .then(data => {
                    if (!data) return;

                    const total = data.total || 0;
                    const progress = data.progress || 0;
                    const percentage = total > 0 ? Math.round((progress / total) * 100) : 0;

                    progressBarInner.style.width = percentage + '%';
                    progressBarInner.textContent = percentage + '%';
                    progressStatus.textContent = data.message || `処理中... ${progress} / ${total}`;

                    if (data.status === 'completed' || data.status === 'failed') {
                        clearInterval(interval);
                        Able(false);
                        let finalMessage;
                        if (data.status === 'failed') {
                            finalMessage = `処理が失敗しました。エラー: ${data.error || '不明'}`;
                            showError(finalMessage);
                        } else {
                            finalMessage = data.result || '処理が完了しました。';
                            showSuccess(finalMessage);
                        }
                        progressStatus.textContent = finalMessage;
                    }
                })
                .catch(error => {
                    clearInterval(interval);
                    console.error('Error polling progress:', error);
                    showError('進捗の取得中にエラーが発生しました。');
                    Able(false);
                });
        }, 2000);
    }

    function showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'flash-message flash-error';
        errorDiv.textContent = message;
        flashMessages.appendChild(errorDiv);
    }

    function showSuccess(message, isHTML = false) {
        const successDiv = document.createElement('div');
        successDiv.className = 'flash-message flash-success';
        if (isHTML) {
            successDiv.innerHTML = message;
        } else {
            successDiv.textContent = message;
        }
        flashMessages.appendChild(successDiv);
    }

    // --- Application Generation ---
    const makeAppBtn = document.getElementById('make-application-btn');
    const applicationForm = document.getElementById('application-form');

    makeAppBtn.addEventListener('click', function () {
        if (!confirm('全参加者の申込書を作成します。処理には数分かかることがあります。よろしいですか？')) {
            return;
        }

        makeAppBtn.disabled = true;
        sendMailBtn.disabled = true; // Disable both buttons
        progressContainer.style.display = 'block';
        progressBarInner.style.width = '0%';
        progressBarInner.textContent = '0%';
        progressStatus.textContent = '作成処理を開始しています...';
        flashMessages.innerHTML = ''; // Clear previous messages

        const formData = new FormData(applicationForm);
        const csrfToken = formData.get('csrf_token');

        fetch("/staff/generate_application", {
            method: 'POST',
            body: new URLSearchParams(formData),
            headers: {
                'X-CSRFToken': csrfToken
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.task_id) {
                pollApplicationProgress(data.task_id);
            } else {
                showError('タスクの開始に失敗しました。');
                Able(false);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            showError('エラーが発生しました。詳細はコンソールを確認してください。');
            Able(false);
        });
    });

    function pollApplicationProgress(taskId) {
        const interval = setInterval(function () {
            fetch(`/staff/application_progress/${taskId}`)
                .then(response => response.json())
                .then(data => {
                    if (!data) return;

                    const total = data.total || 0;
                    const progress = data.progress || 0;
                    const percentage = total > 0 ? Math.round((progress / total) * 100) : 0;

                    progressBarInner.style.width = percentage + '%';
                    progressBarInner.textContent = percentage + '%';
                    progressStatus.textContent = `作成中... ${progress} / ${total}`;

                    if (data.status === 'completed' || data.status === 'failed') {
                        clearInterval(interval);
                        Able(false);
                        let finalMessage;
                        if (data.status === 'failed') {
                            finalMessage = `処理が失敗しました。エラー: ${data.error || '不明'}`;
                            showError(finalMessage);
                        } else {
                            finalMessage = `処理完了。全${total}件の申込書を作成しました。`;
                            const resultLink = `<a href="${data.result}" target="_blank">ここをクリックして確認する</a>`;
                            showSuccess(`${finalMessage} ${resultLink}`, true);
                        }
                        progressStatus.textContent = finalMessage;
                    }
                })
                .catch(error => {
                    clearInterval(interval);
                    console.error('Error polling progress:', error);
                    showError('進捗の取得中にエラーが発生しました。');
                    Able(false);
                });
        }, 2000);
    }

    // --- Task Reminder Emails ---
    const sendTaskRemindersBtn = document.getElementById('send-task-reminders-btn');
    const sendTaskRemindersForm = document.getElementById('send-task-reminders-form');

    if (sendTaskRemindersBtn) {
        sendTaskRemindersBtn.addEventListener('click', function () {
            if (!confirm('タスクが未完了の対象者にリマインドメールを送信します。よろしいですか？')) {
                return;
            }

            makeAppBtn.disabled = true;
            sendMailBtn.disabled = true;
            sendTaskRemindersBtn.disabled = true;

            progressContainer.style.display = 'block';
            progressBarInner.style.width = '0%';
            progressBarInner.textContent = '0%';
            progressStatus.textContent = '送信処理を開始しています...';
            flashMessages.innerHTML = ''; // Clear previous messages

            const formData = new FormData(sendTaskRemindersForm);
            const csrfToken = formData.get('csrf_token');

            fetch("/staff/send_reminders", { // New endpoint
                method: 'POST',
                body: new URLSearchParams(formData),
                headers: {
                    'X-CSRFToken': csrfToken
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.task_id) {
                    pollTaskReminderProgress(data.task_id); // New polling function
                } else {
                    showError(data.error || 'タスクの開始に失敗しました。');
                    Able(false);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                showError('エラーが発生しました。詳細はコンソールを確認してください。');
                Able(false);
            });
        });
    }

    function pollTaskReminderProgress(taskId) {
        const interval = setInterval(function () {
            fetch(`/staff/reminders_progress/${taskId}`) // New progress endpoint
                .then(response => response.json())
                .then(data => {
                    if (!data) return;

                    const total = data.total || 0;
                    const progress = data.progress || 0;
                    const percentage = total > 0 ? Math.round((progress / total) * 100) : 0;

                    progressBarInner.style.width = percentage + '%';
                    progressBarInner.textContent = percentage + '%';

                    if (data.status === 'running') {
                        progressStatus.textContent = `送信中... (${data.message || ''})`;
                    }

                    if (data.status === 'completed' || data.status === 'failed') {
                        clearInterval(interval);
                        Able(false);
                        let finalMessage;
                        if (data.status === 'failed') {
                            finalMessage = `処理が失敗しました。エラー: ${data.error || '不明'}`;
                            showError(finalMessage);
                        } else {
                            finalMessage = `処理完了。${data.result || 0}件のメールを送信しました。`;
                            showSuccess(finalMessage);
                        }
                        progressStatus.textContent = finalMessage;
                    }
                })
                .catch(error => {
                    clearInterval(interval);
                    console.error('Error polling progress:', error);
                    showError('進捗の取得中にエラーが発生しました。');
                    Able(false);
                });
        }, 2000);
    }
    
    function Able(state){
        if(makeAppBtn) makeAppBtn.disabled = state;
        if(sendMailBtn) sendMailBtn.disabled = state;
        if (sendTaskRemindersBtn) sendTaskRemindersBtn.disabled = state;
        if (sendRemandMailBtn) sendRemandMailBtn.disabled = state;
        if (allCheckBtn) allCheckBtn.disabled = state;
    }
});
