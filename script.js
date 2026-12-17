
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("chat-form");
    const input = document.getElementById("question-input");
    const messages = document.getElementById("chat-messages");
    const sendButton = document.getElementById("send-button");
    const newChatButton = document.getElementById("new-chat-button");

    // Image upload elements
    const imageInput = document.getElementById("chat-image-input");
    const imageName = document.getElementById("chat-image-name");
    const removeImageButton = document.getElementById("remove-chat-image");

    if (!form || !input || !messages) return;

    const csrfToken =
        document.querySelector('meta[name="csrf-token"]')?.content || "";

    let chatId = null;
    let previewUrl = null;

    // Display a message in the chat
    function addMessage(role, content, imageFile = null) {
        const welcome = messages.querySelector(".welcome-message");
        if (welcome) welcome.remove();

        const bubble = document.createElement("div");
        bubble.className = `message ${role}`;

        const label = document.createElement("strong");
        label.textContent = role === "user" ? "YOU" : "AI ASSISTANT";

        const text = document.createElement("div");
        text.textContent = content;

        bubble.appendChild(label);
        bubble.appendChild(text);

        // Display attached image preview
        if (imageFile) {
            const preview = document.createElement("div");
            preview.className = "chat-attachment";

            const image = document.createElement("img");
            image.src = URL.createObjectURL(imageFile);
            image.alt = "Attached image";
            image.className = "chat-attachment-preview";

            const filename = document.createElement("small");
            filename.textContent = imageFile.name;

            preview.append(image, filename);
            bubble.appendChild(preview);
        }

        messages.appendChild(bubble);
        messages.scrollTop = messages.scrollHeight;
    }

    // Update selected image information
    function updateImageSelection() {
        const file = imageInput?.files?.[0];

        if (imageName) {
            imageName.textContent = file ? file.name : "";
        }

        if (removeImageButton) {
            removeImageButton.style.display = file ? "inline-block" : "none";
        }
    }

    // Remove selected image
    function removeSelectedImage() {
        if (imageInput) {
            imageInput.value = "";
        }

        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
            previewUrl = null;
        }

        updateImageSelection();
    }

    imageInput?.addEventListener("change", () => {
        const file = imageInput.files?.[0];

        if (!file) {
            updateImageSelection();
            return;
        }

        const allowedTypes = ["image/png", "image/jpeg"];

        if (!allowedTypes.includes(file.type)) {
            alert("Please select a PNG or JPG image.");
            removeSelectedImage();
            return;
        }

        if (file.size > 15 * 1024 * 1024) {
            alert("Image size must not exceed 15 MB.");
            removeSelectedImage();
            return;
        }

        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
        }

        previewUrl = URL.createObjectURL(file);
        updateImageSelection();
    });

    removeImageButton?.addEventListener("click", () => {
        removeSelectedImage();
    });

    // Start a new conversation
    async function startNewChat() {
        const response = await fetch("/chat/new", {
            method: "POST",
            headers: {
                "X-CSRF-Token": csrfToken
            }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Could not start a new chat.");
        }

        chatId = data.chat_id;
        messages.replaceChildren();

        const welcome = document.createElement("div");
        welcome.className = "welcome-message";

        const heading = document.createElement("h3");
        heading.textContent = "New conversation";

        const paragraph = document.createElement("p");
        paragraph.className = "muted";
        paragraph.textContent =
            "Ask a question about your documents or upload an image for analysis.";

        welcome.append(heading, paragraph);
        messages.appendChild(welcome);

        removeSelectedImage();
        input.focus();
    }

    newChatButton?.addEventListener("click", async () => {
        try {
            await startNewChat();
        } catch (error) {
            addMessage("assistant", error.message);
        }
    });

    // Submit question and optional image
    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const question = input.value.trim();
        const imageFile = imageInput?.files?.[0] || null;

        // Allow text-only, image-only, or combined messages
        if (!question && !imageFile) {
            alert("Please enter a question or select an image.");
            return;
        }

        const displayQuestion =
            question || "Please describe and analyze this image.";

        addMessage("user", displayQuestion, imageFile);

        input.value = "";
        sendButton.disabled = true;
        sendButton.textContent = "Thinking...";

        try {
            // FormData sends both text and image to Flask
            const formData = new FormData();

            formData.append("question", question);
            formData.append("chat_id", chatId || "");

            if (imageFile) {
                formData.append("image", imageFile);
            }

            const response = await fetch("/chat/ask", {
                method: "POST",
                headers: {
                    "X-CSRF-Token": csrfToken
                },
                body: formData
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "The request failed.");
            }

            chatId = data.chat_id;

            addMessage("assistant", data.answer);

            removeSelectedImage();

        } catch (error) {
            addMessage("assistant", `Error: ${error.message}`);
        } finally {
            sendButton.disabled = false;
            sendButton.textContent = "Ask AI ↑";
            input.focus();
        }
    });

});
