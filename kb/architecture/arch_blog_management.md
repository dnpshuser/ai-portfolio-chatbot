---
doc_id: arch_blog_management
title: Authenticated Blog Management System Web Application
category: architecture
tech_stack: [Node.js, Express.js, Passport.js, MongoDB, bcrypt, EJS, Bootstrap]
timeframe: "2020-2022"
---

## Architecture & Core Features
Developed a full-stack article and blog publishing platform using Node.js, Express.js, MongoDB, EJS, and Bootstrap that enables users to register, authenticate, publish articles, and engage via comments.

## Authentication & Authorization Controls
- **Session Authentication & Password Hashing:** Implemented user authentication using the **Passport.js** local strategy and secured stored credentials in MongoDB using **bcrypt** cryptographic password hashing.
- **Ownership-Based Access Control:** Enforced authorization checks across routes so post creation, editing, deletion, and commenting privileges dynamically adapt to the authenticated user's identity and ownership level.