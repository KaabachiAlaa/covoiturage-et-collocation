"use client"

import { useRef, useSyncExternalStore } from "react"
import Link from "next/link"
import useSWR from "swr"
import { ArrowLeft, Loader2 } from "lucide-react"
import { SiteHeader } from "@/components/layout/site-header"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { DriverSetupForm } from "@/components/covoiturage/driver-setup-form"
import { PublishRideForm } from "@/components/covoiturage/publish-ride-form"
import { getErrorMessage, refreshAccessToken } from "@/services/api-client"
import { decodeClaims, tokenStore } from "@/services/token-store"
import { usersService } from "@/services/users.service"

function hasSession() {
  return Boolean(tokenStore.getAccessToken() || tokenStore.getRefreshToken())
}

export default function PublishRidePage() {
  const isAuthenticated = useSyncExternalStore(tokenStore.subscribe, hasSession, () => false)
  const isAdmin = useSyncExternalStore(
    tokenStore.subscribe,
    () => decodeClaims(tokenStore.getAccessToken())?.roles.includes("Admin") ?? false,
    () => false,
  )
  const { data: user, error: userError, isLoading: userLoading } = useSWR(isAuthenticated ? "current-profile" : null, () => usersService.getProfile())
  const adminClaimRefreshed = useRef(false)
  const { data: driverProfile, error: driverError, isLoading: driverLoading, mutate: mutateDriver } = useSWR(
    user?.id ? ["driver-profile", user.id] : null,
    () => usersService.getDriverProfile(),
    {
      refreshInterval: (latestProfile) => latestProfile?.status === "pending" ? 5000 : 0,
      onSuccess: async (latestProfile) => {
        if (isAdmin && latestProfile?.status === "approved" && !adminClaimRefreshed.current) {
          adminClaimRefreshed.current = true
          await refreshAccessToken()
        }
      },
    },
  )
  const { data: carProfile, error: carError, isLoading: carLoading, mutate: mutateCar } = useSWR(
    driverProfile ? ["driver-car", user?.id] : null,
    () => usersService.getCarProfile(),
  )

  async function refreshDriverSetup() {
    await Promise.all([mutateDriver(), mutateCar()])
  }

  const setupError = userError || driverError || carError
  const setupLoading = userLoading || (Boolean(user) && driverLoading) || (Boolean(driverProfile) && carLoading)
  const canPublish = driverProfile?.status === "approved" && Boolean(carProfile)

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-3xl px-5 py-10 lg:px-8">
        <Link href="/covoiturage" className="inline-flex items-center gap-2 text-sm text-muted-foreground"><ArrowLeft className="size-4" /> Retour aux trajets</Link>
        <div className="mt-8"><p className="text-sm font-semibold text-primary">Conducteur</p><h1 className="mt-2 text-4xl font-semibold tracking-tight">Publier un trajet</h1><p className="mt-3 text-muted-foreground">Créez votre profil conducteur, ajoutez un véhicule, puis publiez votre trajet.</p></div>
        {!isAuthenticated ? (
          <Card className="mt-8"><CardContent className="p-8 text-center"><h2 className="text-xl font-semibold">Connexion requise</h2><p className="mt-2 text-sm text-muted-foreground">Connectez-vous avant de créer votre profil conducteur.</p><Button asChild className="mt-6"><Link href="/connexion">Se connecter</Link></Button></CardContent></Card>
        ) : setupLoading ? (
          <div className="mt-8 flex flex-col gap-4"><Skeleton className="h-36" /><Skeleton className="h-64" /></div>
        ) : setupError ? (
          <Alert variant="destructive" className="mt-8"><AlertTitle>Impossible de charger votre profil</AlertTitle><AlertDescription>{getErrorMessage(setupError)}</AlertDescription></Alert>
        ) : user?.id ? (
          <div className="mt-8 flex flex-col gap-6">
            <DriverSetupForm userId={user.id} driverProfile={driverProfile ?? null} carProfile={carProfile ?? null} onRefresh={() => void refreshDriverSetup()} isAdmin={isAdmin} />
            {canPublish && <PublishRideForm />}
            {driverProfile?.status === "pending" && <Alert><Loader2 data-icon="inline-start" className="animate-spin" /><AlertTitle>{isAdmin ? "Traitement du dossier" : "En attente de validation"}</AlertTitle><AlertDescription>{isAdmin ? "Vos documents sont en cours de traitement ; votre dossier sera activé automatiquement dès que le téléversement sera terminé." : "Un administrateur doit approuver votre dossier conducteur avant que vous puissiez publier."}</AlertDescription></Alert>}
            {driverProfile?.status === "approved" && !carProfile && <Alert><AlertTitle>Véhicule requis</AlertTitle><AlertDescription>Enregistrez votre véhicule pour pouvoir publier un trajet.</AlertDescription></Alert>}
          </div>
        ) : (
          <Alert variant="destructive" className="mt-8"><AlertTitle>Profil utilisateur incomplet</AlertTitle><AlertDescription>Reconnectez-vous pour charger les informations de votre compte.</AlertDescription></Alert>
        )}
      </main>
    </div>
  )
}
