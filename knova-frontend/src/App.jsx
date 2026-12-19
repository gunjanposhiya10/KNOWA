
import React, { useState } from "react";

import Signup from "./components/Signup";
import Login from "./components/Login";
import Dashboard from "./components/Dashboard";

import "./App.css";

function App() {
    const [page, setPage] = useState("home");

    return (
        <div className="app-container">

            {/* Navigation */}
            {page !== "dashboard" && (
                <header className="navbar">

                    <h1 className="logo">
                        KNOWA<span>.</span>
                    </h1>

                    <div className="nav-buttons">

                        <button
                            className="login-nav"
                            onClick={() => setPage("login")}
                        >
                            Login
                        </button>

                        <button
                            className="signup-nav"
                            onClick={() => setPage("signup")}
                        >
                            Get Started
                        </button>

                    </div>
                </header>
            )}

            {/* Home Page */}
            {page === "home" && (
                <main className="home-content">

                    <div className="hero-text">

                        <span className="hero-label">
                            YOUR PERSONAL KNOWLEDGE SPACE
                        </span>

                        <h2>
                            Turn your documents into
                            <span> knowledge.</span>
                        </h2>

                        <p>
                            Upload your documents, explore information
                            and get intelligent answers from your files.
                            Everything you need to understand more,
                            in one place.
                        </p>

                    </div>

                    <div className="upload-card">

                        <div className="upload-icon">
                            <span>↑</span>
                        </div>

                        <h3>Start with your documents</h3>

                        <p>
                            Upload your files and let KNOWA help you
                            discover what matters.
                        </p>

                        <button
                            className="upload-button"
                            onClick={() => setPage("login")}
                        >
                            Get Started
                        </button>

                        <span className="file-info">
                            PDF · DOCX · PPTX · TXT · Images
                        </span>

                    </div>

                    <div className="features">

                        <div>
                            <span>01</span>
                            <p>Upload documents</p>
                        </div>

                        <div>
                            <span>02</span>
                            <p>Ask intelligent questions</p>
                        </div>

                        <div>
                            <span>03</span>
                            <p>Discover insights</p>
                        </div>

                    </div>

                </main>
            )}

            {/* Login Page */}
            {page === "login" && (
                <div className="auth-page">

                    <button
                        className="back-button"
                        onClick={() => setPage("home")}
                    >
                        ← Back to Home
                    </button>

                    <div className="auth-card">

                        <h1 className="auth-logo">
                            KNOWA<span>.</span>
                        </h1>

                        <p className="auth-tagline">
                            Your Intelligent Knowledge Space
                        </p>

                        <Login
                            onLogin={() => setPage("dashboard")}
                        />

                        <p className="switch-text">
                            Don't have an account?{" "}
                            <button onClick={() => setPage("signup")}>
                                Sign Up
                            </button>
                        </p>

                    </div>
                </div>
            )}

            {/* Signup Page */}
            {page === "signup" && (
                <div className="auth-page">

                    <button
                        className="back-button"
                        onClick={() => setPage("home")}
                    >
                        ← Back to Home
                    </button>

                    <div className="auth-card">

                        <h1 className="auth-logo">
                            KNOWA<span>.</span>
                        </h1>

                        <p className="auth-tagline">
                            Your Intelligent Knowledge Space
                        </p>

                        <Signup />

                        <p className="switch-text">
                            Already have an account?{" "}
                            <button onClick={() => setPage("login")}>
                                Login
                            </button>
                        </p>

                    </div>
                </div>
            )}

            {/* Dashboard Page */}
            {page === "dashboard" && (
                <Dashboard
                    onLogout={() => {
                        localStorage.removeItem("access_token");
                        setPage("home");
                    }}
                />
            )}

        </div>
    );
}

export default App;
