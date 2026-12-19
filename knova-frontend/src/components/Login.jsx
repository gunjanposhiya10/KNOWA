
import React, { useState } from "react";
import axios from "axios";

const API_URL = "http://127.0.0.1:8000";

function Login({ onLogin }) {
    const [formData, setFormData] = useState({
        email: "",
        password: ""
    });

    const [errors, setErrors] = useState({});
    const [message, setMessage] = useState("");
    const [loading, setLoading] = useState(false);

    // Handle input changes
    const handleChange = (event) => {
        const { name, value } = event.target;

        setFormData((previous) => ({
            ...previous,
            [name]: value
        }));

        // Clear error when user edits the field
        setErrors((previous) => ({
            ...previous,
            [name]: ""
        }));

        setMessage("");
    };

    // Validate email and password
    const validateForm = () => {
        const newErrors = {};

        const email = formData.email.trim();
        const password = formData.password;

        const emailPattern =
            /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

        if (!email) {
            newErrors.email = "Email address is required.";
        } else if (!emailPattern.test(email)) {
            newErrors.email = "Please enter a valid email address.";
        }

        if (!password) {
            newErrors.password = "Password is required.";
        } else if (!password.trim()) {
            newErrors.password = "Password cannot contain only spaces.";
        }

        setErrors(newErrors);

        return Object.keys(newErrors).length === 0;
    };

    // Handle login
    const handleSubmit = async (event) => {
        event.preventDefault();

        setMessage("");

        // Validate before API request
        if (!validateForm()) {
            return;
        }

        setLoading(true);

        try {
            const response = await axios.post(
                `${API_URL}/users/login`,
                {
                    email: formData.email.trim(),
                    password: formData.password
                }
            );

            // Store access token
            localStorage.setItem(
                "access_token",
                response.data.access_token
            );

            setMessage("Login successful!");

            // Notify parent component if callback exists
            if (onLogin) {
                onLogin();
            }

        } catch (error) {
            const detail = error.response?.data?.detail;

            setMessage(
                typeof detail === "string"
                    ? detail
                    : "Invalid email or password."
            );

        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="auth-container">

            <h2>Welcome Back to KNOWA</h2>

            <form onSubmit={handleSubmit} noValidate>

                {/* Email */}
                <div className="input-group">

                    <input
                        type="email"
                        name="email"
                        placeholder="Email Address"
                        value={formData.email}
                        onChange={handleChange}
                        className={errors.email ? "input-error" : ""}
                    />

                    {errors.email && (
                        <small className="validation-error">
                            {errors.email}
                        </small>
                    )}

                </div>

                {/* Password */}
                <div className="input-group">

                    <input
                        type="password"
                        name="password"
                        placeholder="Password"
                        value={formData.password}
                        onChange={handleChange}
                        className={errors.password ? "input-error" : ""}
                    />

                    {errors.password && (
                        <small className="validation-error">
                            {errors.password}
                        </small>
                    )}

                </div>

                {/* Login Button */}
                <button type="submit" disabled={loading}>
                    {loading ? "Logging in..." : "Login"}
                </button>

                {/* API Message */}
                {message && (
                    <p className="login-message">
                        {message}
                    </p>
                )}

            </form>

        </div>
    );
}

export default Login;
