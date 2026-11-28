import type { Gender } from "./api"

export type DriverStatus = "pending" | "approved" | "rejected" | "suspended"

export interface UserProfile {
  id: string
  fullName: string
  phoneNumber: string
  gender: Gender | null
  dateOfBirth: string | null
  isAdmin?: boolean
  canModerate?: boolean
}

export interface DriverProfile {
  id: number
  licenseExpiryDate?: string | null
  status: DriverStatus
  createdAt?: string
  driverProfilePhoto?: string | null
  driverLicenseFront?: string | null
  driverLicenseBack?: string | null
  tripsOfferedCount?: number | null
  rating?: number | null
}

export interface CarProfile {
  id: number
  model: string
  color: string
  plate: string
  numOfSeats: number
  licenseExpiryDate?: string | null
  createdAt?: string
  carPhoto?: string | null
  carLicenseFront?: string | null
  carLicenseBack?: string | null
}

export interface PublicDriverProfile {
  userId: string
  fullName: string
  status: DriverStatus
}

export interface PendingDriverRequest {
  driverProfileId: number
  fullName?: string | null
  phoneNumber?: string | null
  createdAt?: string | null
  driverPhoto?: string | null
}

export interface DriverReviewDetails {
  profileId: number
  fullName?: string | null
  phoneNumber?: string | null
  driverStatus: string | number
  driverLicenseExpiryDate?: string | null
  profileCreationDate?: string | null
  driverPhoto?: string | null
  driverLicenseFront?: string | null
  driverLicenseBack?: string | null
  model?: string | null
  color?: string | null
  plate?: string | null
  numOfSeats?: number
  carPhoto?: string | null
  carLicenseFront?: string | null
  carLicenseBack?: string | null
  carLicenseExpiryDate?: string | null
}

export interface Review {
  id: number
  textReview?: string | null
  stars: number
  createdAt: string
  updatedAt?: string
  driverName?: string
  rideBookingId?: number
}

export interface CreateReviewRequest {
  rideBookingId: number
  textReview?: string
  stars: number
}

export interface Wallet {
  balance: string
  lockedBalance: string
  currency: string
}

export interface DriverProfileForm {
  driverProfilePhoto?: File
  driverLicenseFront?: File
  driverLicenseBack?: File
  licenseExpiryDate: string
}

export interface CarForm {
  model: string
  color: string
  plate: string
  licenseExpiryDate: string
  numOfSeats: number
  carPhoto?: File
  carLicenseFront?: File
  carLicenseBack?: File
}
