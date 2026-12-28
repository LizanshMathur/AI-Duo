---
id: javascript-interactions
name: JavaScript Interactions
version: 1.0.0
description: Build functional browser-only controls and simple tools.
tags: calculator, quiz, flashcards, filter, interaction
author: AI Duo
license: MIT
---
# Instructions

Use deterministic plain JavaScript for clear UI interactions. Attach event listeners from app.js rather than inline attributes. Validate user input and handle empty/error states. Update DOM with textContent and safe element APIs; avoid eval, untrusted HTML, external calls, credential collection and deceptive functionality. Keep data in page memory for preview; do not depend on persistent storage without separately tested supported behavior. Design semantic, testable controls and predictable state transitions.
