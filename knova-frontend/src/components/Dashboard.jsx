
import React, { useEffect, useRef, useState } from "react";
import axios from "axios";
import "./Dashboard.css";

const API_URL = "http://127.0.0.1:8000";

function Dashboard({ onLogout }) {
    const [documents, setDocuments] = useState([]);
    const [userName, setUserName] = useState("User");

    const [loading, setLoading] = useState(true);
    const [uploading, setUploading] = useState(false);

    const [message, setMessage] = useState("");
    const [error, setError] = useState("");

    const [activeMenuDocumentId, setActiveMenuDocumentId] = useState(null);

    const [sidebarWidth, setSidebarWidth] = useState(260);
    const [isResizing, setIsResizing] = useState(false);

    const [previewDocument, setPreviewDocument] = useState(null);
    const [previewUrl, setPreviewUrl] = useState("");
    const [previewHtml, setPreviewHtml] = useState("");
    const [previewLoading, setPreviewLoading] = useState(false);
    const [previewError, setPreviewError] = useState("");

    const fileInputRef = useRef(null);

    const token = localStorage.getItem("access_token");

    const api = axios.create({
        baseURL: API_URL,
        headers: {
            Authorization: `Bearer ${token}`
        }
    });

    // Get the correct original filename
    const getDocumentName = (doc) => {
        return (
            doc?.original_filename ||
            doc?.filename ||
            doc?.title ||
            "document"
        );
    };

    // Get file extension
    const getDocumentExtension = (doc) => {
        const filename = getDocumentName(doc);
        return filename.split(".").pop().toLowerCase();
    };

    const getErrorMessage = (err) => {
        return (
            err.response?.data?.detail ||
            err.response?.data?.message ||
            err.message ||
            "Something went wrong."
        );
    };

    const fetchUser = async () => {
        try {
            const response = await api.get("/users/me");

            const data = response.data;
            const user = data.user || data;

            setUserName(
                user.full_name ||
                user.name ||
                user.username ||
                user.email?.split("@")[0] ||
                "User"
            );

        } catch (err) {
            console.error("Profile error:", err);
        }
    };

    // Fetch documents
    const fetchDocuments = async () => {
        try {
            const response = await api.get("/documents");
            const data = response.data;

            setDocuments(
                Array.isArray(data)
                    ? data
                    : data.documents || []
            );

        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchUser();
        fetchDocuments();
    }, []);

    // Sidebar resizing
    useEffect(() => {
        if (!isResizing) return;

        const handleMouseMove = (e) => {
            const newWidth = Math.min(
                420,
                Math.max(200, e.clientX)
            );

            setSidebarWidth(newWidth);
        };

        const handleMouseUp = () => {
            setIsResizing(false);
        };

        window.addEventListener("mousemove", handleMouseMove);
        window.addEventListener("mouseup", handleMouseUp);

        return () => {
            window.removeEventListener("mousemove", handleMouseMove);
            window.removeEventListener("mouseup", handleMouseUp);
        };
    }, [isResizing]);

    // Upload documents
    const handleUpload = async (e) => {
        const files = Array.from(e.target.files || []);

        if (!files.length) return;

        setUploading(true);
        setMessage("");
        setError("");

        const allowedExtensions = [
            "pdf", "doc", "docx", "ppt", "pptx",
            "txt", "jpg", "jpeg", "png"
        ];

        try {
            for (const file of files) {
                const extension = file.name
                    .split(".")
                    .pop()
                    .toLowerCase();

                if (!allowedExtensions.includes(extension)) {
                    throw new Error(
                        `${file.name}: This file type is not supported.`
                    );
                }

                if (file.size > 10 * 1024 * 1024) {
                    throw new Error(
                        `${file.name}: File size must be below 10 MB.`
                    );
                }

                const formData = new FormData();
                formData.append("title", file.name);
                formData.append("file", file);

                await api.post("/documents/upload", formData);
            }

            setMessage("Document uploaded successfully!");
            await fetchDocuments();

        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setUploading(false);

            if (fileInputRef.current) {
                fileInputRef.current.value = "";
            }
        }
    };

    // Download document
    const handleDownload = async (doc) => {
        setError("");
        setMessage("");
        setActiveMenuDocumentId(null);

        try {
            const response = await api.get(
                `/documents/${doc.id}/download`,
                { responseType: "blob" }
            );

            const blobUrl = URL.createObjectURL(response.data);
            const link = document.createElement("a");

            link.href = blobUrl;
            link.download = getDocumentName(doc);

            document.body.appendChild(link);
            link.click();
            link.remove();

            setTimeout(() => {
                URL.revokeObjectURL(blobUrl);
            }, 1000);

        } catch (err) {
            setError("Unable to download document.");
        }
    };

    // Delete document
    const handleDelete = async (doc) => {
        setActiveMenuDocumentId(null);

        const confirmed = window.confirm(
            `Are you sure you want to delete "${getDocumentName(doc)}"?`
        );

        if (!confirmed) return;

        try {
            await api.delete(`/documents/${doc.id}`);

            setDocuments((previous) =>
                previous.filter((item) => item.id !== doc.id)
            );

            if (previewDocument?.id === doc.id) {
                closePreview();
            }

            setMessage("Document deleted successfully!");
            setError("");

        } catch (err) {
            setError(getErrorMessage(err));
        }
    };

    // Preview document
    const handleView = async (doc) => {
        setActiveMenuDocumentId(null);

        setPreviewDocument(doc);
        setPreviewUrl("");
        setPreviewHtml("");
        setPreviewError("");
        setPreviewLoading(true);

        try {
            const extension = getDocumentExtension(doc);

            // PDF, DOC, DOCX, PPT and PPTX use PDF preview
            if (
                ["pdf", "doc", "docx", "ppt", "pptx"].includes(extension)
            ) {
                const previewResponse = await api.get(
                    `/documents/${doc.id}/preview`,
                    { responseType: "blob" }
                );

                const pdfBlob = new Blob(
                    [previewResponse.data],
                    { type: "application/pdf" }
                );

                setPreviewUrl(URL.createObjectURL(pdfBlob));

            } else if (
                ["jpg", "jpeg", "png"].includes(extension)
            ) {
                const response = await api.get(
                    `/documents/${doc.id}/download`,
                    { responseType: "blob" }
                );

                const imageBlob = new Blob(
                    [response.data],
                    { type: response.data.type || "image/*" }
                );

                setPreviewUrl(URL.createObjectURL(imageBlob));

            } else if (extension === "txt") {
                const response = await api.get(
                    `/documents/${doc.id}/download`,
                    { responseType: "blob" }
                );

                const text = await response.data.text();

                setPreviewHtml(
                    `<pre>${text.replace(/[&<>"]/g, (char) => ({
                        "&": "&amp;",
                        "<": "&lt;",
                        ">": "&gt;",
                        '"': "&quot;"
                    })[char])}</pre>`
                );

            } else {
                setPreviewError(
                    "Preview is not supported for this file type. You can download the document instead."
                );
            }

        } catch (err) {
            console.error("Preview error:", err);
            setPreviewError(getErrorMessage(err));
        } finally {
            setPreviewLoading(false);
        }
    };

    // Close preview
    const closePreview = () => {
        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
        }

        setPreviewDocument(null);
        setPreviewUrl("");
        setPreviewHtml("");
        setPreviewError("");
        setPreviewLoading(false);
    };

    // File icon
    const getFileIcon = (filename) => {
        const extension = (filename || "")
            .split(".")
            .pop()
            .toLowerCase();

        if (extension === "pdf") return "PDF";

        if (["jpg", "jpeg", "png"].includes(extension)) {
            return "IMG";
        }

        if (["doc", "docx"].includes(extension)) {
            return "DOC";
        }

        if (["ppt", "pptx"].includes(extension)) {
            return "PPT";
        }

        if (extension === "txt") return "TXT";

        return "FILE";
    };

    // Logout
    const handleLogout = () => {
        localStorage.removeItem("access_token");

        if (onLogout) {
            onLogout();
        }
    };

    return (
        <div className="dashboard-container">

            {/* SIDEBAR */}
            <aside
                className="sidebar"
                style={{
                    width: `${sidebarWidth}px`,
                    flexBasis: `${sidebarWidth}px`
                }}
            >
                <div className="sidebar-top">

                    <div className="logo">
                        <div className="logo-icon">K</div>
                        <span>KNOWA</span>
                    </div>

                    <button
                        className="new-chat-button"
                        onClick={() => {
                            closePreview();
                            setMessage("");
                            setError("");
                        }}
                    >
                        <span>＋</span>
                        New Chat
                    </button>

                    <div className="sidebar-section">
                        <p className="sidebar-heading">MY DOCUMENTS</p>

                        <div className="documents-sidebar">
                            {loading ? (
                                <p className="sidebar-empty">
                                    Loading documents...
                                </p>
                            ) : documents.length === 0 ? (
                                <p className="sidebar-empty">
                                    No documents uploaded yet.
                                </p>
                            ) : (
                                documents.map((doc) => {
                                    const filename = getDocumentName(doc);

                                    return (
                                        <div
                                            className={`sidebar-document-row ${
                                                previewDocument?.id === doc.id
                                                    ? "active-document"
                                                    : ""
                                            }`}
                                            key={doc.id}
                                        >
                                            <button
                                                className="sidebar-document-button"
                                                onClick={() => handleView(doc)}
                                                title={filename}
                                            >
                                                <span className="file-icon">
                                                    {getFileIcon(filename)}
                                                </span>

                                                <span className="sidebar-document-name">
                                                    {filename}
                                                </span>
                                            </button>

                                            <button
                                                className="sidebar-menu-button"
                                                onClick={(e) => {
                                                    e.stopPropagation();

                                                    setActiveMenuDocumentId(
                                                        activeMenuDocumentId === doc.id
                                                            ? null
                                                            : doc.id
                                                    );
                                                }}
                                                title="More options"
                                            >
                                                ⋮
                                            </button>

                                            {activeMenuDocumentId === doc.id && (
                                                <div
                                                    className="sidebar-document-menu"
                                                    onClick={(e) => e.stopPropagation()}
                                                >
                                                    <button
                                                        onClick={() =>
                                                            handleDownload(doc)
                                                        }
                                                    >
                                                        <span>↓</span>
                                                        Download
                                                    </button>

                                                    <button
                                                        className="delete-action"
                                                        onClick={() =>
                                                            handleDelete(doc)
                                                        }
                                                    >
                                                        <span>⌫</span>
                                                        Delete
                                                    </button>
                                                </div>
                                            )}
                                        </div>
                                    );
                                })
                            )}
                        </div>
                    </div>
                </div>

                {/* SIDEBAR BOTTOM */}
                <div className="sidebar-bottom">
                    <div className="profile-section">
                        <div className="profile-avatar">
                            {userName.charAt(0).toUpperCase()}
                        </div>

                        <div className="profile-details">
                            <strong>{userName}</strong>
                            <span>My Account</span>
                        </div>
                    </div>

                    <button
                        className="logout-button"
                        onClick={handleLogout}
                    >
                        <span>↪</span>
                        Logout
                    </button>
                </div>
            </aside>

            {/* RESIZE HANDLE */}
            <div
                className="sidebar-resizer"
                onMouseDown={() => setIsResizing(true)}
                title="Drag to resize sidebar"
            />

            {/* MAIN CONTENT */}
            <main className="main-content">

                <header className="topbar">
                    <span className="topbar-title">Workspace</span>

                    <div className="topbar-right">
                        <span className="status-dot"></span>
                        <span>Personal Workspace</span>
                    </div>
                </header>

                <div className="workspace-content">

                    <section className="welcome-section">
                        <p className="welcome-label">
                            YOUR PERSONAL AI WORKSPACE
                        </p>

                        <h1>
                            Welcome back, {userName}.
                        </h1>

                        <p className="welcome-description">
                            Upload your documents and keep everything
                            organised in one place.
                        </p>
                    </section>

                    {message && (
                        <div className="success-message">
                            {message}
                        </div>
                    )}

                    {error && (
                        <div className="error-message">
                            {error}
                        </div>
                    )}

                    {/* UPLOAD SECTION */}
                    <section className="upload-section">
                        <div className="upload-icon">↑</div>

                        <h2>Upload your documents</h2>

                        <p>
                            Add PDF, Word, PowerPoint, text or image files.
                        </p>

                        <input
                            type="file"
                            ref={fileInputRef}
                            onChange={handleUpload}
                            multiple
                            accept=".pdf,.doc,.docx,.ppt,.pptx,.txt,.jpg,.jpeg,.png"
                            hidden
                        />

                        <button
                            className="upload-button"
                            onClick={() => fileInputRef.current?.click()}
                            disabled={uploading}
                        >
                            {uploading ? "Uploading..." : "＋ Upload Files"}
                        </button>

                        <span className="upload-note">
                            Supported files: PDF, DOC, DOCX, PPT, PPTX, TXT, JPG, PNG
                            <br />
                            Maximum file size: 10 MB per file
                        </span>
                    </section>

                    <div className="dashboard-footer">
                        Your documents are organised and ready in the sidebar.
                    </div>

                </div>
            </main>

            {/* DOCUMENT PREVIEW */}
            {previewDocument && (
                <div className="preview-overlay">
                    <div className="preview-modal">

                        <div className="preview-header">
                            <div className="preview-title">
                                <span className="file-icon">
                                    {getFileIcon(
                                        getDocumentName(previewDocument)
                                    )}
                                </span>

                                <strong>
                                    {getDocumentName(previewDocument)}
                                </strong>
                            </div>

                            <div className="preview-header-actions">
                                <button
                                    className="preview-download"
                                    onClick={() =>
                                        handleDownload(previewDocument)
                                    }
                                >
                                    ↓ Download
                                </button>

                                <button
                                    className="preview-close"
                                    onClick={closePreview}
                                    title="Close preview"
                                >
                                    ×
                                </button>
                            </div>
                        </div>

                        <div className="preview-content">
                            {previewLoading ? (
                                <div className="preview-message">
                                    Loading preview...
                                </div>
                            ) : previewError ? (
                                <div className="preview-message">
                                    {previewError}
                                </div>
                            ) : previewUrl ? (
                                ["jpg", "jpeg", "png"].includes(
                                    getDocumentExtension(previewDocument)
                                ) ? (
                                    <img
                                        src={previewUrl}
                                        alt="Document preview"
                                        className="image-preview"
                                    />
                                ) : (
                                    <iframe
                                        src={previewUrl}
                                        title="Document Preview"
                                        className="pdf-preview"
                                    />
                                )
                            ) : previewHtml ? (
                                <div
                                    className="docx-preview"
                                    dangerouslySetInnerHTML={{
                                        __html: previewHtml
                                    }}
                                />
                            ) : null}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

export default Dashboard;
