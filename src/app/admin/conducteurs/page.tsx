import { DriverRequests } from "@/components/admin/driver-requests"

export const metadata = {
  title: "Modération des conducteurs | Covoiturage et Colocation",
  description: "Examinez les dossiers conducteurs et gérez les demandes de validation.",
}

export default function DriverModerationPage() {
  return <DriverRequests />
}
