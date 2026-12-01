from rest_framework.permissions import BasePermission


class IsPlatformAdmin(BasePermission):
    message = "Admin role required."

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user and request.user.is_authenticated and request.user.is_platform_admin
        )


class IsKycVerified(BasePermission):
    message = "KYC verification is required to move funds."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_kyc_verified)
