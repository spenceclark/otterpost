import { useState } from "react";
import { ArrowRight } from "lucide-react";
import otto from "../../artwork/Otter courier waving with a parcel-2.png";
import { ApiError, dispatch, login } from "./demo";

export function SignIn() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return <section className="hero signin">
    <form onSubmit={async event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      setBusy(true);
      try {
        const session = await login(String(data.get("username")), String(data.get("password")));
        location.replace(session.role === "operator" ? "/dispatch" : location.pathname === "/phone" ? "/phone" : "/");
      } catch (error) {
        setError(error instanceof ApiError ? error.message : "Couldn’t reach OtterPost.");
        setBusy(false);
      }
    }}>
      <h1>{dispatch ? "Dispatch" : "My parcel"}</h1>
      <p>Sign in with your OtterPost account.</p>
      <label>Username<input name="username" autoComplete="username" required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy}>Sign in <ArrowRight /></button>
    </form>
    <img src={otto} alt="" />
  </section>;
}
