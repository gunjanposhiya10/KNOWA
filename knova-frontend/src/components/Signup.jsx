
import React, { useState } from "react";
import axios from "axios";

const API_URL = "http://127.0.0.1:8000";

function Signup() {
    const [formData, setFormData] = useState({
        full_name: "",
        email: "",
        password: ""
    });

    const [message, setMessage] = useState("");

    const handleChange = (e) => {
        setFormData({
            ...formData,
            [e.target.name]: e.target.value
        });
    };

    const handleSubmit = async (e) => {
        e.preventDefault();

        try {
            const response = await axios.post(
                `${API_URL}/users`,
                formData
            );

            setMessage("Account created successfully!");

            setFormData({
                full_name: "",
                email: "",
                password: ""
            });

        } catch (error) {
            setMessage(
                error.response?.data?.detail || "Signup failed."
            );
        }
    };

    return (
        <div className="auth-container">
            <h2>Create Your KNOWA Account</h2>

            <form onSubmit={handleSubmit}>
                <input
                    type="text"
                    name="full_name"
                    placeholder="Full Name"
                    value={formData.full_name}
                    onChange={handleChange}
                    required
                />

                <input
                    type="email"
                    name="email"
                    placeholder="Email Address"
                    value={formData.email}
                    onChange={handleChange}
                    required
                />

                <input
                    type="password"
                    name="password"
                    placeholder="Password (minimum 8 characters)"
                    value={formData.password}
                    onChange={handleChange}
                    minLength="8"
                    required
                />

                <button type="submit">Create Account</button>
            </form>

            {message && <p>{message}</p>}
        </div>
    );
}

export default Signup;
