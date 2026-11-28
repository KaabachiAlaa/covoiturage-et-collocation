"use client"

import { useState } from "react"
import { Loader2, ShieldCheck } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { getErrorMessage } from "@/services/api-client"
import { usersService } from "@/services/users.service"
import type { CarProfile, DriverProfile } from "@/types/user"

function uploadValue(data: FormData, key: string) {
  const value = data.get(key)
  return value instanceof File && value.size > 0 ? value : undefined
}

export function DriverSetupForm({
  userId,
  driverProfile,
  carProfile,
  onRefresh,
  isAdmin,
}: {
  userId: string
  driverProfile: DriverProfile | null
  carProfile: CarProfile | null
  onRefresh: () => void
  isAdmin: boolean
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function submitDriver(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    const data = new FormData(event.currentTarget)
    try {
      await usersService.createDriverProfile(userId, {
        licenseExpiryDate: String(data.get("licenseExpiryDate")),
        driverProfilePhoto: uploadValue(data, "driverProfilePhoto"),
        driverLicenseFront: uploadValue(data, "driverLicenseFront"),
        driverLicenseBack: uploadValue(data, "driverLicenseBack"),
      })
      toast.success("Votre dossier conducteur a été envoyé.")
      onRefresh()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  async function submitCar(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    const data = new FormData(event.currentTarget)
    try {
      await usersService.addCar(userId, {
        model: String(data.get("model")),
        color: String(data.get("color")),
        plate: String(data.get("plate")),
        licenseExpiryDate: String(data.get("licenseExpiryDate")),
        numOfSeats: Number(data.get("numOfSeats")),
        carPhoto: uploadValue(data, "carPhoto"),
        carLicenseFront: uploadValue(data, "carLicenseFront"),
        carLicenseBack: uploadValue(data, "carLicenseBack"),
      })
      toast.success("Votre véhicule a été enregistré.")
      onRefresh()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-5">
      {driverProfile && <Alert><ShieldCheck data-icon="inline-start" /><AlertTitle>Dossier conducteur <Badge variant={driverProfile.status === "approved" ? "default" : "secondary"}>{driverProfile.status}</Badge></AlertTitle><AlertDescription>{driverProfile.status === "pending" ? isAdmin ? "Le dossier de votre compte administrateur sera activé automatiquement après le traitement des documents." : "Votre dossier attend la validation d'un administrateur. Vous pourrez publier un trajet après approbation." : driverProfile.status === "approved" ? "Votre profil conducteur est actif." : "Votre dossier n'est pas approuvé. Contactez un administrateur pour le réexaminer."}</AlertDescription></Alert>}
      {!driverProfile && <Card><CardHeader><CardTitle>Créer votre profil conducteur</CardTitle><CardDescription>{isAdmin ? "Votre dossier administrateur sera approuvé automatiquement." : "Les profils sont validés avant la publication des trajets."}</CardDescription></CardHeader><CardContent>
        <form onSubmit={submitDriver} className="flex flex-col gap-4"><FieldGroup className="grid gap-4 md:grid-cols-2"><Field><FieldLabel htmlFor="driver-license-expiry">Expiration du permis</FieldLabel><Input id="driver-license-expiry" name="licenseExpiryDate" type="date" required /></Field><Field><FieldLabel htmlFor="driver-photo">Photo conducteur (facultative)</FieldLabel><Input id="driver-photo" name="driverProfilePhoto" type="file" accept="image/*" /></Field><Field><FieldLabel htmlFor="license-front">Permis — recto (facultatif)</FieldLabel><Input id="license-front" name="driverLicenseFront" type="file" accept="image/*,.pdf" /></Field><Field><FieldLabel htmlFor="license-back">Permis — verso (facultatif)</FieldLabel><Input id="license-back" name="driverLicenseBack" type="file" accept="image/*,.pdf" /></Field></FieldGroup><Button type="submit" disabled={busy}>{busy && <Loader2 data-icon="inline-start" className="animate-spin" />}Envoyer mon dossier</Button></form>
      </CardContent></Card>}
      {driverProfile && !carProfile && <Card><CardHeader><CardTitle>Ajouter votre véhicule</CardTitle><CardDescription>Enregistrez une voiture pour préparer vos trajets.</CardDescription></CardHeader><CardContent>
        <form onSubmit={submitCar} className="flex flex-col gap-4"><FieldGroup className="grid gap-4 md:grid-cols-2"><Field><FieldLabel htmlFor="car-model">Modèle</FieldLabel><Input id="car-model" name="model" required maxLength={120} /></Field><Field><FieldLabel htmlFor="car-color">Couleur</FieldLabel><Input id="car-color" name="color" required maxLength={60} /></Field><Field><FieldLabel htmlFor="car-plate">Immatriculation</FieldLabel><Input id="car-plate" name="plate" required maxLength={32} /></Field><Field><FieldLabel htmlFor="car-seats">Nombre de places (conducteur inclus)</FieldLabel><Input id="car-seats" name="numOfSeats" type="number" min="2" max="9" defaultValue="5" required /></Field><Field><FieldLabel htmlFor="car-license-expiry">Expiration de la carte grise</FieldLabel><Input id="car-license-expiry" name="licenseExpiryDate" type="date" required /></Field><Field><FieldLabel htmlFor="car-photo">Photo du véhicule (facultative)</FieldLabel><Input id="car-photo" name="carPhoto" type="file" accept="image/*" /></Field><Field><FieldLabel htmlFor="car-document-front">Carte grise — recto (facultatif)</FieldLabel><Input id="car-document-front" name="carLicenseFront" type="file" accept="image/*,.pdf" /></Field><Field><FieldLabel htmlFor="car-document-back">Carte grise — verso (facultatif)</FieldLabel><Input id="car-document-back" name="carLicenseBack" type="file" accept="image/*,.pdf" /></Field></FieldGroup><Button type="submit" disabled={busy}>{busy && <Loader2 data-icon="inline-start" className="animate-spin" />}Enregistrer le véhicule</Button></form>
      </CardContent></Card>}
      {carProfile && <Card><CardHeader><CardTitle>Véhicule enregistré</CardTitle><CardDescription>{carProfile.model} · {carProfile.color} · {carProfile.plate} · {carProfile.numOfSeats} places</CardDescription></CardHeader></Card>}
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    </div>
  )
}
