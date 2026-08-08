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

// ---- Dashboard ----
export async function getDashboard() {
  const { data } = await api.get("/dashboard");
  return data;
}

// ---- Tasks ----
export async function listTasks(params = {}) {
  const { data } = await api.get("/tasks", { params });
  return data.tasks;
}

export async function createTask(payload) {
  const { data } = await api.post("/tasks", payload);
  return data.task;
}

export async function updateTask(id, payload) {
  const { data } = await api.put(`/tasks/${id}`, payload);
  return data.task;
}

export async function completeTask(id) {
  const { data } = await api.post(`/tasks/${id}/complete`);
  return data.task;
}

export async function deleteTask(id) {
  const { data } = await api.delete(`/tasks/${id}`);
  return data;
}

// ---- Notifications ----
export async function listNotifications(unreadOnly = false) {
  const { data } = await api.get("/notifications", { params: unreadOnly ? { unread: "1" } : {} });
  return data;
}

export async function markNotificationRead(id) {
  const { data } = await api.post(`/notifications/${id}/read`);
  return data.notification;
}

export async function markAllNotificationsRead() {
  const { data } = await api.post("/notifications/read-all");
  return data;
}

// ---- Weather ----
export async function getCurrentWeather(refresh = false) {
  const { data } = await api.get("/weather/current", { params: refresh ? { refresh: "1" } : {} });
  return data.weather;
}

export async function getWeatherAlerts() {
  const { data } = await api.get("/weather/alerts");
  return data.alerts;
}

export async function getWeatherMap() {
  const { data } = await api.get("/weather/map");
  return data;
}

// ---- Finance ----
export async function getBudget(year) {
  const { data } = await api.get("/finance/budget", { params: year ? { year } : {} });
  return data.budget;
}

export async function setBudget(payload) {
  const { data } = await api.post("/finance/budget", payload);
  return data.budget;
}

export async function listExpenses(farmId) {
  const { data } = await api.get("/finance/expenses", { params: farmId ? { farm_id: farmId } : {} });
  return data.expenses;
}

export async function createExpense(payload) {
  const { data } = await api.post("/finance/expenses", payload);
  return data.expense;
}

export async function deleteExpense(id) {
  const { data } = await api.delete(`/finance/expenses/${id}`);
  return data;
}

export async function listIncome(farmId) {
  const { data } = await api.get("/finance/income", { params: farmId ? { farm_id: farmId } : {} });
  return data.income;
}

export async function createIncome(payload) {
  const { data } = await api.post("/finance/income", payload);
  return data.income;
}

export async function deleteIncome(id) {
  const { data } = await api.delete(`/finance/income/${id}`);
  return data;
}

export async function getFinanceSummary(year) {
  const { data } = await api.get("/finance/summary", { params: year ? { year } : {} });
  return data;
}
