const API_BASE = "/api/v1";

export type TokenResponse = { access_token: string; token_type: string };

export async function registerUser(email: string, password: string): Promise<void> {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Registration failed (${res.status})`);
  }
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  const body = new URLSearchParams();
  body.set("username", email);
  body.set("password", password);
  const res = await fetch(`${API_BASE}/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  if (!res.ok) {
    throw new Error("Invalid credentials");
  }
  return res.json();
}

export type Submission = {
  id: string;
  user_id: string;
  name: string;
  age: number;
  place_of_living: string;
  gender: string;
  country_of_origin: string;
  description: string | null;
  classification_label: string;
  classification_confidence: number;
  created_at: string;
};

export type AdminSubmission = Submission & {
  photo_object_key: string;
  photo_content_type: string;
};

export async function listMySubmissions(token: string): Promise<Submission[]> {
  const res = await fetch(`${API_BASE}/submissions`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Could not load submissions");
  return res.json();
}

export async function createSubmission(
  token: string,
  payload: {
    name: string;
    age: number;
    place_of_living: string;
    gender: string;
    country_of_origin: string;
    description: string;
    photo: File;
  },
): Promise<Submission> {
  const fd = new FormData();
  fd.set("name", payload.name);
  fd.set("age", String(payload.age));
  fd.set("place_of_living", payload.place_of_living);
  fd.set("gender", payload.gender);
  fd.set("country_of_origin", payload.country_of_origin);
  if (payload.description.trim()) fd.set("description", payload.description);
  fd.set("photo", payload.photo);
  const res = await fetch(`${API_BASE}/submissions`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: fd,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || "Upload failed");
  }
  return res.json();
}

export async function adminList(
  token: string,
  params: Record<string, string | undefined>,
): Promise<AdminSubmission[]> {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v) qs.set(k, v);
  }
  const res = await fetch(`${API_BASE}/admin/submissions?${qs.toString()}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (res.status === 403) throw new Error("Admin access required");
  if (!res.ok) throw new Error("Could not load admin data");
  return res.json();
}

export async function fetchPhotoBlob(
  token: string,
  submissionId: string,
  admin: boolean,
): Promise<{ url: string; revoke: () => void }> {
  const path = admin
    ? `${API_BASE}/admin/submissions/${submissionId}/photo`
    : `${API_BASE}/submissions/${submissionId}/photo`;
  const res = await fetch(path, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error("Could not load photo");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  return { url, revoke: () => URL.revokeObjectURL(url) };
}
