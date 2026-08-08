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

// ---- AI ----
export async function getAIBrief() {
  const { data } = await api.get("/ai/brief");
  return data.brief;
}

export async function listRecommendations(status) {
  const { data } = await api.get("/ai/recommendations", { params: status ? { status } : {} });
  return data.recommendations;
}

export async function generateRecommendations() {
  const { data } = await api.post("/ai/recommendations/generate");
  return data.recommendations;
}

export async function acceptRecommendation(id, note) {
  const { data } = await api.post(`/ai/recommendations/${id}/accept`, { note });
  return data;
}

export async function ignoreRecommendation(id, note) {
  const { data } = await api.post(`/ai/recommendations/${id}/ignore`, { note });
  return data.recommendation;
}

export async function logRecommendationOutcome(id, payload) {
  const { data } = await api.post(`/ai/recommendations/${id}/outcome`, payload);
  return data;
}

export async function askAI(question) {
  const { data } = await api.post("/ai/ask", { question });
  return data;
}

export async function listAIMemory(scope) {
  const { data } = await api.get("/ai/memory", { params: scope ? { scope } : {} });
  return data.memory;
}

// ---- Scanner ----
export async function uploadScan(payload) {
  const { data } = await api.post("/scan", payload);
  return data.scan;
}

export async function listScans(fieldId) {
  const { data } = await api.get("/scan", { params: fieldId ? { field_id: fieldId } : {} });
  return data.scans;
}

export async function getScan(id) {
  const { data } = await api.get(`/scan/${id}`);
  return data.scan;
}

export async function confirmScan(id, confirmation, note) {
  const { data } = await api.post(`/scan/${id}/confirm`, { confirmation, note });
  return data.scan;
}

export async function followUpScan(id, result) {
  const { data } = await api.post(`/scan/${id}/follow-up`, { result });
  return data.scan;
}

// ---- Company OS (Phase 3) ----
export async function getCompanyDashboard() {
  const { data } = await api.get("/company");
  return data;
}

export async function listCompanyProducts() {
  const { data } = await api.get("/company/products");
  return data.products;
}

export async function createCompanyProduct(payload) {
  const { data } = await api.post("/company/products", payload);
  return data.product;
}

export async function updateCompanyProduct(id, payload) {
  const { data } = await api.put(`/company/products/${id}`, payload);
  return data.product;
}

export async function updateProductInventory(id, payload) {
  const { data } = await api.put(`/company/products/${id}/inventory`, payload);
  return data.inventory;
}

export async function deactivateProduct(id) {
  const { data } = await api.delete(`/company/products/${id}`);
  return data;
}

export async function listCompanyOrders(status) {
  const { data } = await api.get("/company/orders", { params: status ? { status } : {} });
  return data.orders;
}

export async function advanceOrderStatus(id, status) {
  const { data } = await api.post(`/company/orders/${id}/status`, { status });
  return data.order;
}

export async function getCompanyVerification() {
  const { data } = await api.get("/company/verification");
  return data;
}

export async function submitVerification(business_info, documents) {
  const { data } = await api.post("/company/verification/submit", { business_info, documents });
  return data.verification;
}

export async function completeCompanyProfile(company_name, business_type) {
  const { data } = await api.post("/onboarding/company/profile", { company_name, business_type });
  return data;
}

// ---- Farmer Marketplace (Phase 3) ----
export async function browseProducts(params = {}) {
  const { data } = await api.get("/marketplace/products", { params });
  return data;
}

export async function getProduct(id) {
  const { data } = await api.get(`/marketplace/products/${id}`);
  return data.product;
}

export async function listProductReviews(id) {
  const { data } = await api.get(`/marketplace/products/${id}/reviews`);
  return data.reviews;
}

export async function addProductReview(id, rating, review_text) {
  const { data } = await api.post(`/marketplace/products/${id}/reviews`, { rating, review_text });
  return data.review;
}

export async function listMyOrders(status) {
  const { data } = await api.get("/marketplace/orders", { params: status ? { status } : {} });
  return data.orders;
}

export async function placeOrder(payload) {
  const { data } = await api.post("/marketplace/orders", payload);
  return data.order;
}

export async function disputeOrder(id, reason) {
  const { data } = await api.post(`/marketplace/orders/${id}/dispute`, { reason });
  return data.order;
}

// ---- Equipment Marketplace (Phase 3) ----
export async function listEquipment(params = {}) {
  const { data } = await api.get("/equipment", { params });
  return data.listings;
}

export async function createEquipmentListing(payload) {
  const { data } = await api.post("/equipment", payload);
  return data.listing;
}

export async function updateEquipmentListing(id, payload) {
  const { data } = await api.put(`/equipment/${id}`, payload);
  return data.listing;
}

export async function requestEquipmentBooking(listingId, payload) {
  const { data } = await api.post(`/equipment/${listingId}/book`, payload);
  return data.booking;
}

export async function listEquipmentBookings() {
  const { data } = await api.get("/equipment/bookings");
  return data.bookings;
}

export async function confirmEquipmentBooking(id) {
  const { data } = await api.post(`/equipment/bookings/${id}/confirm`);
  return data.booking;
}

export async function completeEquipmentBooking(id) {
  const { data } = await api.post(`/equipment/bookings/${id}/complete`);
  return data.booking;
}

export async function cancelEquipmentBooking(id) {
  const { data } = await api.post(`/equipment/bookings/${id}/cancel`);
  return data.booking;
}

// ---- Labor Marketplace (Phase 3) ----
export async function listLaborPosts(params = {}) {
  const { data } = await api.get("/labor", { params });
  return data.posts;
}

export async function createLaborPost(payload) {
  const { data } = await api.post("/labor", payload);
  return data.post;
}

export async function getLaborPost(id) {
  const { data } = await api.get(`/labor/${id}`);
  return data.post;
}

export async function applyToLaborPost(id, payload) {
  const { data } = await api.post(`/labor/${id}/apply`, payload);
  return data.application;
}

export async function reviewLaborApplication(id, decision) {
  const { data } = await api.post(`/labor/applications/${id}/review`, { decision });
  return data.application;
}

// ============ Phase 4: India-Specific Differentiators ============

// ---- Government Schemes & Insurance (Part J.3) ----
export async function listSchemes(category) {
  const { data } = await api.get("/schemes/", { params: { category } });
  return data;
}

export async function getSchemeMatches() {
  const { data } = await api.get("/schemes/matches");
  return data;
}

export async function updateSchemeEnrollment(matchId, payload) {
  const { data } = await api.patch(`/schemes/matches/${matchId}/enrollment`, payload);
  return data.match;
}

export async function listInsurancePolicies() {
  const { data } = await api.get("/schemes/insurance/policies");
  return data.policies;
}

export async function addInsurancePolicy(payload) {
  const { data } = await api.post("/schemes/insurance/policies", payload);
  return data.policy;
}

export async function fileInsuranceClaim(payload) {
  const { data } = await api.post("/schemes/insurance/claims", payload);
  return data;
}

export async function submitInsuranceClaim(claimId) {
  const { data } = await api.post(`/schemes/insurance/claims/${claimId}/submit`);
  return data;
}

export async function listInsuranceClaims() {
  const { data } = await api.get("/schemes/insurance/claims");
  return data.claims;
}

// ---- Regional Pest & Disease Network (Part E.4) ----
export async function listRegionalAlerts(params = {}) {
  const { data } = await api.get("/regional-alerts/", { params });
  return data;
}

export async function contributeScan(scanId, consent = true) {
  const { data } = await api.post("/regional-alerts/contributions", { scan_id: scanId, consent });
  return data;
}

export async function withdrawScanContribution(scanId) {
  const { data } = await api.post(`/regional-alerts/contributions/${scanId}/withdraw`);
  return data;
}

// ---- Expert & Agronomist Consultation (Part J.1) ----
export async function listExperts(params = {}) {
  const { data } = await api.get("/experts/", { params });
  return data;
}

export async function getExpert(id) {
  const { data } = await api.get(`/experts/${id}`);
  return data.expert;
}

export async function requestConsultation(payload) {
  const { data } = await api.post("/experts/consultations", payload);
  return data.consultation;
}

export async function listMyConsultations() {
  const { data } = await api.get("/experts/consultations");
  return data.consultations;
}

export async function rateConsultation(id, rating) {
  const { data } = await api.post(`/experts/consultations/${id}/rate`, { rating });
  return data.consultation;
}

// ---- Community & Knowledge Layer (Part J.2) ----
export async function listCommunityPosts(params = {}) {
  const { data } = await api.get("/community/posts", { params });
  return data;
}

export async function getCommunityPost(id) {
  const { data } = await api.get(`/community/posts/${id}`);
  return data;
}

export async function createCommunityPost(payload) {
  const { data } = await api.post("/community/posts", payload);
  return data.post;
}

export async function upvoteCommunityPost(id) {
  const { data } = await api.post(`/community/posts/${id}/upvote`);
  return data;
}

export async function createCommunityReply(postId, body) {
  const { data } = await api.post(`/community/posts/${postId}/replies`, { body });
  return data;
}

export async function upvoteCommunityReply(id) {
  const { data } = await api.post(`/community/replies/${id}/upvote`);
  return data;
}

// ---- Gamification (Part O.5) ----
export async function getGamificationStats() {
  const { data } = await api.get("/gamification/stats");
  return data;
}

// ---- SMS Channels (Part H.5) ----
export async function listSmsChannels() {
  const { data } = await api.get("/notifications/sms-channels");
  return data.channels;
}

// ---- Admin OS (Part L) ----
export async function getAdminOverview() {
  const { data } = await api.get("/admin/");
  return data;
}

export async function listAdminFarmers(params = {}) {
  const { data } = await api.get("/admin/farmers", { params });
  return data;
}

export async function suspendFarmer(id) {
  const { data } = await api.post(`/admin/farmers/${id}/suspend`);
  return data;
}

export async function reactivateFarmer(id) {
  const { data } = await api.post(`/admin/farmers/${id}/reactivate`);
  return data;
}

export async function verifyFarmer(id) {
  const { data } = await api.post(`/admin/farmers/${id}/verify`);
  return data;
}

export async function listAdminCompanies() {
  const { data } = await api.get("/admin/companies");
  return data.companies;
}

export async function reviewCompanyVerification(verId, decision, rejectionReason) {
  const { data } = await api.post(`/admin/verification/${verId}/review`, {
    decision, rejection_reason: rejectionReason,
  });
  return data;
}

export async function getAdminAIControl() {
  const { data } = await api.get("/admin/ai");
  return data;
}

export async function listAlertRules() {
  const { data } = await api.get("/admin/alerts/rules");
  return data.rules;
}

export async function createAlertRule(payload) {
  const { data } = await api.post("/admin/alerts/rules", payload);
  return data.rule;
}

export async function toggleAlertRule(id, enabled) {
  const { data } = await api.patch(`/admin/alerts/rules/${id}`, { enabled });
  return data.rule;
}

export async function deleteAlertRule(id) {
  const { data } = await api.delete(`/admin/alerts/rules/${id}`);
  return data;
}

export async function listAuditLogs(params = {}) {
  const { data } = await api.get("/admin/audit-logs", { params });
  return data;
}

export async function getSystemHealth() {
  const { data } = await api.get("/admin/system-health");
  return data;
}

export async function getModerationQueue() {
  const { data } = await api.get("/admin/moderation");
  return data;
}
