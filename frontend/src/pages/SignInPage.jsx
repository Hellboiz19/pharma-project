
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_URL } from "../config";

function SignInPage({ onLogin }) {
  const navigate = useNavigate();

  const [form, setForm] = useState({
    identifier: "",
    password: "",
  });

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;

    setForm((prev) => ({
      ...prev,
      [name]: value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (loading) return;

    setError("");
    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/auth/signin/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(form),
      });

      const data = await response.json();

      if (!response.ok) {
        const messages = Object.values(data).flat().join(" ");
        setError(messages || "Credenziali non valide.");
        return;
      }

      localStorage.setItem("authToken", data.token);
      localStorage.setItem("authUser", JSON.stringify(data.user));

      if (onLogin) {
        onLogin(data.user, data.token);
      }

      navigate("/");
    } catch {
      setError("Impossibile contattare il server Django.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <h1>Sign In</h1>

      <form className="form" onSubmit={handleSubmit}>
        <label>
          Username / email

          <input
            type="text"
            name="identifier"
            value={form.identifier}
            onChange={handleChange}
            required
          />
        </label>

        <label>
          Password

          <input
            type="password"
            name="password"
            value={form.password}
            onChange={handleChange}
            required
          />
        </label>

        <div className="auth-links">
          <Link to="/forgot-password">
            Forgot password?
          </Link>
        </div>

        {error && <p className="error">{error}</p>}

        <button className="btn" type="submit" disabled={loading}>
          {loading ? "Accesso..." : "Sign In"}
        </button>
      </form>

      <p>
        Non hai ancora un account?{" "}
        <Link to="/signup">Sign Up</Link>
      </p>
    </div>
  );
}

export default SignInPage;
