
import { useState } from "react";
import { Link } from "react-router-dom";
import { API_URL } from "../config";

function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (loading) return;

    setMessage("");
    setError("");
    setLoading(true);

    try {
      const response = await fetch(
        `${API_URL}/auth/forgot-password/`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ email }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        setError(
          Object.values(data).flat().join(" ") ||
          "Impossibile inviare la richiesta."
        );
        return;
      }

      setMessage(data.message);
      setEmail("");
    } catch {
      setError("Impossibile contattare il server Django.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <h1>Forgot Password</h1>

      <p>
        Inserisci l'indirizzo email associato al tuo account.
        Riceverai le istruzioni per reimpostare la password.
      </p>

      <form className="form" onSubmit={handleSubmit}>
        <label>
          Indirizzo email

          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>

        {message && (
          <p className="success">{message}</p>
        )}

        {error && (
          <p className="error">{error}</p>
        )}

        <button
          className="btn"
          type="submit"
          disabled={loading}
        >
          {loading ? "Invio..." : "Invia link di recupero"}
        </button>
      </form>

      <p>
        <Link to="/signin">Torna al Sign In</Link>
      </p>
    </div>
  );
}

export default ForgotPasswordPage;
