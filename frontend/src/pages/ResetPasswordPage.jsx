
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { API_URL } from "../config";

function ResetPasswordPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const [form, setForm] = useState({
    new_password: "",
    password_confirm: "",
  });

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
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
    setMessage("");

    if (!uid || !token) {
      setError("Il link di recupero non è valido.");
      return;
    }

    if (form.new_password !== form.password_confirm) {
      setError("Le password non coincidono.");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/auth/reset-password/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          uid,
          token,
          new_password: form.new_password,
          password_confirm: form.password_confirm,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        const messages = Object.values(data).flat().join(" ");
        setError(messages || "Impossibile aggiornare la password.");
        return;
      }

      setMessage(data.message);
      setForm({
        new_password: "",
        password_confirm: "",
      });

      setTimeout(() => {
        navigate("/signin");
      }, 2000);

    } catch {
      setError("Impossibile contattare il server Django.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <h1>Reset Password</h1>

      <p>Inserisci la nuova password e confermala.</p>

      <form className="form" onSubmit={handleSubmit}>
        <label>
          Nuova password

          <input
            type="password"
            name="new_password"
            value={form.new_password}
            onChange={handleChange}
            required
          />
        </label>

        <label>
          Conferma nuova password

          <input
            type="password"
            name="password_confirm"
            value={form.password_confirm}
            onChange={handleChange}
            required
          />
        </label>

        {error && <p className="error">{error}</p>}

        {message && <p className="success">{message}</p>}

        <button
          className="btn"
          type="submit"
          disabled={loading || !uid || !token}
        >
          {loading ? "Aggiornamento..." : "Reimposta password"}
        </button>
      </form>

      <p>
        <Link to="/signin">Torna al Sign In</Link>
      </p>
    </div>
  );
}

export default ResetPasswordPage;
