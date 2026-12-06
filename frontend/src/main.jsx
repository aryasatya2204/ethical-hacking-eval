import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { GoogleOAuthProvider } from "@react-oauth/google";
import App from "./App";
import { AuthProvider } from "./auth";
import "./index.css";

const googleId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
const tree = (
  <BrowserRouter>
    <AuthProvider>
      <App />
    </AuthProvider>
  </BrowserRouter>
);

createRoot(document.getElementById("root")).render(
  googleId ? <GoogleOAuthProvider clientId={googleId}>{tree}</GoogleOAuthProvider> : tree
);
