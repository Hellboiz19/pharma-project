
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { API_URL } from "../config";

function VerifyEmailPage() {
  const [searchParams] = useSearchParams();

  const uid = searchParams.get("uid");
  const token = searchParams.get("token");

  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const requestStarted = useRef(false);

  useEffect(() => {
    if (!uid || !token) {
      setError("Il link di verifica non è valido.");
      setLoading(false);
      return;
    }

    if (requestStarted.current) return;
    requestStarted.current = true;

    const verifyEmail = async () => {
      try {
        const response = await fetch(
          `${API_URL}/auth/verify-email/`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
            },
            body: JSON.stringify({ uid, token }),
          }
        );

        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            data.error ||
            data.detail ||
            "Impossibile verificare l'indirizzo email."
          );
        }

        setMessage(data.message);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    verifyEmail();
  }, [uid, token]);

  return (
    <div className="auth-container">
      <h1>Verifica email</h1>

      {loading && (
        <p>Verifica del tuo indirizzo email in corso...</p>
      )}

      {message && (
        <>
          <p className="success">{message}</p>

          <Link to="/signin" className="btn">
            Vai al Sign In
          </Link>
        </>
      )}

      {error && (
        <>
          <p className="error">{error}</p>

          <Link to="/signup">
            Torna alla registrazione
          </Link>
        </>
      )}
    </div>
  );
}

export default VerifyEmailPage;
