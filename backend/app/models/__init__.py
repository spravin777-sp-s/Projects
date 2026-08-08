from app.models.user import User, Role
from app.models.profile import FarmerProfile, CompanyProfile
from app.models.farm import Farm, Field, CropAssignment
from app.models.task import Task, Notification
from app.models.weather import WeatherData, WeatherAlert
from app.models.finance import Budget, Expense, Income
from app.models.ai import AIMemory, AIRecommendation, OutcomeLog
from app.models.scan import CropScan
from app.models.marketplace import (
    Product, Inventory, Order, OrderItem, ProductReview,
    PRODUCT_CATEGORIES, ORDER_STATUSES, PAYMENT_STATUSES,
)
from app.models.company import CompanyVerification, VERIFICATION_STATUSES
from app.models.equipment_labor import (
    EquipmentListing, EquipmentBooking, LaborPost, LaborApplication,
    MACHINE_TYPES, EQUIPMENT_BOOKING_STATUSES,
    LABOR_TYPES, LABOR_POST_STATUSES, LABOR_APPLICATION_STATUSES,
)
from app.models.schemes import (
    GovernmentScheme, SchemeEligibilityMatch, InsurancePolicy, InsuranceClaim,
    SCHEME_CATEGORIES, INSURANCE_TYPES, INSURANCE_CLAIM_STATUSES, CLAIM_TRIGGERS,
)
from app.models.regional_alerts import (
    RegionalPestReport, ScanContribution, ALERT_PRIORITIES,
)
from app.models.experts import (
    ExpertProfile, Consultation,
    EXPERT_TYPES, CONSULTATION_TYPES, CONSULTATION_STATUSES,
)
from app.models.community import (
    CommunityGroup, CommunityPost, CommunityReply,
    COMMUNITY_POST_TYPES, COMMUNITY_REPLY_STATUSES,
)
from app.models.gamification import StreakRecord, Badge
from app.models.notifications import NotificationChannel, SmsDelivery
from app.models.admin import AuditLog, AlertRule, SystemMetric

__all__ = [
    "User",
    "Role",
    "FarmerProfile",
    "CompanyProfile",
    "Farm",
    "Field",
    "CropAssignment",
    "Task",
    "Notification",
    "WeatherData",
    "WeatherAlert",
    "Budget",
    "Expense",
    "Income",
    "AIMemory",
    "AIRecommendation",
    "OutcomeLog",
    "CropScan",
    "Product",
    "Inventory",
    "Order",
    "OrderItem",
    "ProductReview",
    "CompanyVerification",
    "EquipmentListing",
    "EquipmentBooking",
    "LaborPost",
    "LaborApplication",
    "PRODUCT_CATEGORIES",
    "ORDER_STATUSES",
    "PAYMENT_STATUSES",
    "VERIFICATION_STATUSES",
    "MACHINE_TYPES",
    "EQUIPMENT_BOOKING_STATUSES",
    "LABOR_TYPES",
    "LABOR_POST_STATUSES",
    "LABOR_APPLICATION_STATUSES",
    # Phase 4
    "GovernmentScheme",
    "SchemeEligibilityMatch",
    "InsurancePolicy",
    "InsuranceClaim",
    "SCHEME_CATEGORIES",
    "INSURANCE_TYPES",
    "INSURANCE_CLAIM_STATUSES",
    "CLAIM_TRIGGERS",
    "RegionalPestReport",
    "ScanContribution",
    "ALERT_PRIORITIES",
    "ExpertProfile",
    "Consultation",
    "EXPERT_TYPES",
    "CONSULTATION_TYPES",
    "CONSULTATION_STATUSES",
    "CommunityGroup",
    "CommunityPost",
    "CommunityReply",
    "COMMUNITY_POST_TYPES",
    "COMMUNITY_REPLY_STATUSES",
    # Phase 5
    "StreakRecord",
    "Badge",
    "NotificationChannel",
    "SmsDelivery",
    # Phase 6
    "AuditLog",
    "AlertRule",
    "SystemMetric",
]
