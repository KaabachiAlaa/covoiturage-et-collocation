import type { Paginated } from "@/types/api"
import type {
  CarForm,
  CarProfile,
  CreateReviewRequest,
  DriverProfile,
  DriverStatus,
  DriverProfileForm,
  DriverReviewDetails,
  PendingDriverRequest,
  PublicDriverProfile,
  Review,
  UserProfile,
  Wallet,
} from "@/types/user"
import { apiRequest } from "./api-client"

function toFormData(values: Record<string, string | number | File | undefined>) {
  const form = new FormData()
  for (const [key, value] of Object.entries(values)) {
    if (value === undefined) continue
    form.append(key.charAt(0).toUpperCase() + key.slice(1), value instanceof File ? value : String(value))
  }
  return form
}

function normalizeDriverStatus(status: string | number): DriverStatus {
  const value = String(status).toLowerCase()
  if (["0", "1", "2", "pendingimageupload", "imageuploadfailed", "pending"].includes(value)) return "pending"
  if (["3", "active", "approved"].includes(value)) return "approved"
  if (["4", "rejected"].includes(value)) return "rejected"
  return "suspended"
}

export const usersService = {
  getProfile: () => apiRequest<UserProfile>("/api/Profile"),

  async getDriverProfile() {
    const profile = await apiRequest<(Omit<DriverProfile, "status"> & { status: string | number }) | null>("/api/Profile/driver")
    return profile ? { ...profile, status: normalizeDriverStatus(profile.status) } : null
  },

  getCarProfile: () => apiRequest<CarProfile | null>("/api/Profile/driver/car"),

  async getPublicDriverProfile(userId: string) {
    const profile = await apiRequest<Omit<PublicDriverProfile, "status"> & { status: string | number }>(
      `/api/Profile/driver/${encodeURIComponent(userId)}`,
    )
    return { ...profile, status: normalizeDriverStatus(profile.status) }
  },

  /** POST when the user has no photo yet, PUT to replace it. */
  uploadProfileImage: (image: File, replace: boolean) =>
    apiRequest("/api/Profile/image", { method: replace ? "PUT" : "POST", formData: toFormData({ image }) }),

  createDriverProfile: (userId: string, values: DriverProfileForm) =>
    apiRequest(`/api/users/${encodeURIComponent(userId)}/driver-profile`, {
      method: "POST",
      formData: toFormData({ ...values }),
    }),

  addCar: (userId: string, values: CarForm) =>
    apiRequest(`/api/users/${encodeURIComponent(userId)}/driver-profile/car`, {
      method: "POST",
      formData: toFormData({ ...values }),
    }),

  getWallet: () => apiRequest<Wallet>("/api/Wallet"),
}

export const driverModerationService = {
  getPending: (page = 1, pageSize = 10) =>
    apiRequest<Paginated<PendingDriverRequest>>("/api/moderator/driver-requests/pending", {
      query: { page, pageSize },
    }),

  getDetails: (driverId: number) =>
    apiRequest<DriverReviewDetails>(`/api/moderator/driver-requests/${driverId}`),

  approve: (driverId: number) =>
    apiRequest(`/api/moderator/driver-requests/${driverId}/approve`, { method: "POST" }),

  reject: (driverId: number) =>
    apiRequest(`/api/moderator/driver-requests/${driverId}/reject`, { method: "POST" }),
}

export const reviewsService = {
  byDriver: (driverProfileId: number) => apiRequest<Review[]>(`/api/reviews/driver/${driverProfileId}`),

  byBooking: (rideBookingId: number) => apiRequest<Review>(`/api/reviews/ride-booking/${rideBookingId}`),

  create: (payload: CreateReviewRequest) => apiRequest("/api/reviews", { method: "POST", body: payload }),
}
