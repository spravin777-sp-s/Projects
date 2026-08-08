import api, {
  getAccessToken,
  setTokens,
  clearTokens,
} from "./client";

export async function register({ name, phone, password, role, preferred_language }) {
  const { data } = await api.post("/auth/register", {
    name,
    phone,
    password,
    role,
    preferred_language,
  });
  setTokens(data.access_token, data.refresh_token);
  return data;
}

export async function login({ phone, password }) {
  const { data } = await api.post("/auth/login", { phone, password });
  setTokens(data.access_token, data.refresh_token);
  return data;
}

export async function fetchMe() {
  const { data } = await api.get("/auth/me");
  return data.user;
}

export function logout() {
  clearTokens();
}

export function isAuthenticated() {
  return !!getAccessToken();
}

export async function listCrops() {
  const { data } = await api.get("/onboarding/crops");
  return data;
}

export async function completeFarmerOnboarding({ latitude, longitude, location_label, crop }) {
  const { data } = await api.post("/onboarding/farmer/complete", {
    latitude,
    longitude,
    location_label,
    crop,
  });
  return data;
}

export async function getFarmerProfile() {
  const { data } = await api.get("/onboarding/farmer/profile");
  return data;
}

export async function listFarms() {
  const { data } = await api.get("/farms");
  return data.farms;
}

export async function createFarm(payload) {
  const { data } = await api.post("/farms", payload);
  return data.farm;
}

export async function getFarm(id) {
  const { data } = await api.get(`/farms/${id}`);
  return data.farm;
}

export async function updateFarm(id, payload) {
  const { data } = await api.put(`/farms/${id}`, payload);
  return data.farm;
}

export async function deleteFarm(id) {
  const { data } = await api.delete(`/farms/${id}`);
  return data;
}

export async function createField(farmId, payload) {
  const { data } = await api.post(`/farms/${farmId}/fields`, payload);
  return data.field;
}

export async function assignCrop(farmId, fieldId, payload) {
  const { data } = await api.post(`/farms/${farmId}/fields/${fieldId}/crops`, payload);
  return data.crop_assignment;
}
