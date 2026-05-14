import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import {
  adminList,
  createSubmission,
  fetchPhotoBlob,
  listMySubmissions,
  login,
  registerUser,
  type AdminSubmission,
  type Submission,
} from "./api";

const TOKEN_KEY = "wn_token";

function useSession() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));

  const save = (t: string) => {
    localStorage.setItem(TOKEN_KEY, t);
    setToken(t);
  };

  const clear = () => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
  };

  return { token, save, clear };
}

function PhotoThumb({ token, id, admin }: { token: string; id: string; admin?: boolean }) {
  const [src, setSrc] = useState<string | undefined>();

  useEffect(() => {
    let revoke: (() => void) | undefined;
    let cancelled = false;
    void (async () => {
      try {
        const { url, revoke: rv } = await fetchPhotoBlob(token, id, !!admin);
        if (cancelled) rv();
        else {
          revoke = rv;
          setSrc(url);
        }
      } catch {
        // ignore thumbnail failures in UI
      }
    })();
    return () => {
      cancelled = true;
      revoke?.();
    };
  }, [token, id, admin]);

  if (!src) return <div className="muted">Loading…</div>;
  return <img className="thumb" src={src} alt="" />;
}

function LoginPage({ onAuthed }: { onAuthed: (t: string) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const nav = useNavigate();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const t = await login(email, password);
      onAuthed(t.access_token);
      nav("/app");
    } catch {
      setError("Login failed. Check your email and password.");
    }
  }

  return (
    <div className="card">
      <h2>Sign in</h2>
      <p className="muted">Use the seeded admin account from `.env` or register a new user.</p>
      <form className="grid" onSubmit={submit}>
        <div>
          <label htmlFor="email">Email</label>
          <input id="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
        </div>
        <div>
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />
        </div>
        {error ? <div className="muted">{error}</div> : null}
        <button type="submit">Continue</button>
      </form>
    </div>
  );
}

function RegisterPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const nav = useNavigate();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      await registerUser(email, password);
      setMsg("Account created. You can sign in now.");
      setTimeout(() => nav("/"), 900);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Registration failed");
    }
  }

  return (
    <div className="card">
      <h2>Create account</h2>
      <form className="grid" onSubmit={submit}>
        <div>
          <label htmlFor="remail">Email</label>
          <input id="remail" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        </div>
        <div>
          <label htmlFor="rpass">Password (min 8)</label>
          <input
            id="rpass"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password"
          />
        </div>
        {msg ? <div className="muted">{msg}</div> : null}
        <button type="submit">Register</button>
      </form>
    </div>
  );
}

function UserApp({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [items, setItems] = useState<Submission[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [age, setAge] = useState(30);
  const [place_of_living, setPlace] = useState("");
  const [gender, setGender] = useState("unspecified");
  const [country_of_origin, setCountry] = useState("");
  const [description, setDescription] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);

  async function refresh() {
    setError(null);
    try {
      setItems(await listMySubmissions(token));
    } catch {
      setError("Could not load your submissions.");
    }
  }

  useEffect(() => {
    void refresh();
  }, [token]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!photo) {
      setError("Please choose a photo.");
      return;
    }
    setError(null);
    try {
      await createSubmission(token, {
        name,
        age,
        place_of_living,
        gender,
        country_of_origin,
        description,
        photo,
      });
      setPhoto(null);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  }

  return (
    <div className="grid two">
      <div className="card">
        <h2>New submission</h2>
        <p className="muted">Uploads are validated server-side (type, size, structure) before storage.</p>
        <form className="grid" onSubmit={submit}>
          <div>
            <label>Photo</label>
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
          </div>
          <div>
            <label>Name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div>
            <label>Age</label>
            <input type="number" min={1} max={120} value={age} onChange={(e) => setAge(Number(e.target.value))} required />
          </div>
          <div>
            <label>Place of living</label>
            <input value={place_of_living} onChange={(e) => setPlace(e.target.value)} required />
          </div>
          <div>
            <label>Gender</label>
            <input value={gender} onChange={(e) => setGender(e.target.value)} required />
          </div>
          <div>
            <label>Country of origin</label>
            <input value={country_of_origin} onChange={(e) => setCountry(e.target.value)} required />
          </div>
          <div>
            <label>Description (optional)</label>
            <textarea rows={4} value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>
          {error ? <div className="muted">{error}</div> : null}
          <button type="submit">Submit</button>
        </form>
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: "1rem", alignItems: "baseline" }}>
          <h2>Your submissions</h2>
          <button className="secondary" type="button" onClick={() => void refresh()}>
            Refresh
          </button>
        </div>
        {!items ? <div className="muted">Loading…</div> : null}
        {items && items.length === 0 ? <div className="muted">No submissions yet.</div> : null}
        {items?.map((s) => (
          <div key={s.id} style={{ borderTop: "1px solid rgba(148,163,184,0.18)", paddingTop: "0.75rem", marginTop: "0.75rem" }}>
            <div style={{ display: "flex", gap: "0.75rem" }}>
              <PhotoThumb token={token} id={s.id} />
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 700 }}>{s.name}</div>
                <div className="muted">
                  {s.age} • {s.gender} • {s.place_of_living} • {s.country_of_origin}
                </div>
                <div style={{ marginTop: "0.35rem" }}>
                  <span className="pill">{s.classification_label}</span>{" "}
                  <span className="muted">{(s.classification_confidence * 100).toFixed(1)}%</span>
                </div>
                <div className="muted" style={{ marginTop: "0.35rem" }}>
                  {new Date(s.created_at).toLocaleString()}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="card" style={{ gridColumn: "1 / -1" }}>
        <button className="secondary" type="button" onClick={onLogout}>
          Sign out
        </button>
      </div>
    </div>
  );
}

function AdminPage({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [rows, setRows] = useState<AdminSubmission[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState({
    age_min: "",
    age_max: "",
    gender: "",
    place_of_living: "",
    country_of_origin: "",
  });

  async function run() {
    setError(null);
    try {
      setRows(
        await adminList(token, {
          age_min: filters.age_min || undefined,
          age_max: filters.age_max || undefined,
          gender: filters.gender || undefined,
          place_of_living: filters.place_of_living || undefined,
          country_of_origin: filters.country_of_origin || undefined,
        }),
      );
    } catch (e) {
      setRows(null);
      setError(e instanceof Error ? e.message : "Failed");
    }
  }

  useEffect(() => {
    void run();
  }, [token]);

  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <h2>Admin submissions</h2>
          <p className="muted">Filters map to indexed columns on the submission service.</p>
        </div>
        <button className="secondary" type="button" onClick={onLogout}>
          Sign out
        </button>
      </div>

      <div className="grid two" style={{ marginTop: "1rem" }}>
        <div>
          <label>Age min</label>
          <input value={filters.age_min} onChange={(e) => setFilters({ ...filters, age_min: e.target.value })} />
        </div>
        <div>
          <label>Age max</label>
          <input value={filters.age_max} onChange={(e) => setFilters({ ...filters, age_max: e.target.value })} />
        </div>
        <div>
          <label>Gender (exact match, case-insensitive)</label>
          <input value={filters.gender} onChange={(e) => setFilters({ ...filters, gender: e.target.value })} />
        </div>
        <div>
          <label>Place contains</label>
          <input value={filters.place_of_living} onChange={(e) => setFilters({ ...filters, place_of_living: e.target.value })} />
        </div>
        <div style={{ gridColumn: "1 / -1" }}>
          <label>Country contains</label>
          <input value={filters.country_of_origin} onChange={(e) => setFilters({ ...filters, country_of_origin: e.target.value })} />
        </div>
      </div>
      <div style={{ marginTop: "0.75rem" }}>
        <button type="button" onClick={() => void run()}>
          Apply filters
        </button>
      </div>

      {error ? <div className="muted" style={{ marginTop: "0.75rem" }}>{error}</div> : null}

      {!rows ? <div className="muted" style={{ marginTop: "0.75rem" }}>Loading…</div> : null}
      {rows && rows.length === 0 ? <div className="muted" style={{ marginTop: "0.75rem" }}>No rows.</div> : null}

      {rows && rows.length > 0 ? (
        <div style={{ overflowX: "auto", marginTop: "1rem" }}>
          <table>
            <thead>
              <tr>
                <th>Photo</th>
                <th>Who</th>
                <th>Meta</th>
                <th>Classification</th>
                <th>Storage</th>
                <th>When</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>
                    <PhotoThumb token={token} id={r.id} admin />
                  </td>
                  <td>
                    <div style={{ fontWeight: 700 }}>{r.name}</div>
                    <div className="muted">user {r.user_id}</div>
                  </td>
                  <td>
                    <div>
                      {r.age} / {r.gender}
                    </div>
                    <div className="muted">{r.place_of_living}</div>
                    <div className="muted">{r.country_of_origin}</div>
                    {r.description ? <div className="muted">{r.description}</div> : null}
                  </td>
                  <td>
                    <div className="pill">{r.classification_label}</div>
                    <div className="muted">{(r.classification_confidence * 100).toFixed(1)}%</div>
                  </td>
                  <td className="muted">
                    <div style={{ wordBreak: "break-all" }}>{r.photo_object_key}</div>
                    <div>{r.photo_content_type}</div>
                  </td>
                  <td className="muted">{new Date(r.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}

function App() {
  const session = useSession();
  const authed = useMemo(() => Boolean(session.token), [session.token]);

  return (
    <div className="layout">
      <header>
        <div>
          <h1 style={{ margin: 0, fontSize: "1.25rem" }}>WorkNomad Photo Classification</h1>
          <div className="muted">Home assessment demo (microservices + Docker + CI/CD)</div>
        </div>
        <nav>
          {!authed ? (
            <>
              <Link to="/">Login</Link>
              <Link to="/register">Register</Link>
            </>
          ) : (
            <>
              <Link to="/app">Submit</Link>
              <Link to="/admin">Admin</Link>
            </>
          )}
        </nav>
      </header>

      <Routes>
        <Route
          path="/"
          element={
            authed ? (
              <Navigate to="/app" replace />
            ) : (
              <LoginPage onAuthed={(t) => session.save(t)} />
            )
          }
        />
        <Route path="/register" element={authed ? <Navigate to="/app" replace /> : <RegisterPage />} />
        <Route
          path="/app"
          element={session.token ? <UserApp token={session.token} onLogout={session.clear} /> : <Navigate to="/" replace />}
        />
        <Route
          path="/admin"
          element={session.token ? <AdminPage token={session.token} onLogout={session.clear} /> : <Navigate to="/" replace />}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}

export default App;
