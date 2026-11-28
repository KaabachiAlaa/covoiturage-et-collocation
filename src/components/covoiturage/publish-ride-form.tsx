"use client"

import { useState } from "react"
import { Check, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { getErrorMessage } from "@/services/api-client"
import { ridesService } from "@/services/rides.service"
import { TUNISIAN_CITIES, findCity } from "@/lib/cities"
import { Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectTrigger, SelectValue } from "@/components/ui/select"

const citiesByGovernorate = TUNISIAN_CITIES.reduce<Record<string, typeof TUNISIAN_CITIES>>((groups, city) => {
  groups[city.governorate] = [...(groups[city.governorate] ?? []), city]
  return groups
}, {})

export function PublishRideForm() {
  const [busy, setBusy] = useState(false)
  const [departureCity, setDepartureCity] = useState("")
  const [arrivalCity, setArrivalCity] = useState("")
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const startCity = findCity(departureCity)
    const endCity = findCity(arrivalCity)
    if (!startCity || !endCity) {
      setError("Sélectionnez une ville de départ et une ville d’arrivée.")
      return
    }
    setBusy(true)
    setError("")
    setMessage("")
    try {
      await ridesService.create({
        startLatitude: startCity.latitude,
        startLongitude: startCity.longitude,
        startAddress: [String(data.get("departure") ?? "").trim(), startCity.name].filter(Boolean).join(", "),
        endLatitude: endCity.latitude,
        endLongitude: endCity.longitude,
        endAddress: [String(data.get("arrival") ?? "").trim(), endCity.name].filter(Boolean).join(", "),
        departureTime: new Date(String(data.get("date"))).toISOString(),
        totalSeats: Number(data.get("seats")),
        pricePerSeat: Number(data.get("price")),
        waitingTimeMinutes: Number(data.get("waiting")),
        ridePreferences: {
          musicAllowed: data.get("music") === "on",
          noSmoking: data.get("smoking") === "on",
          petsWelcomed: false,
          openToConversation: true,
        },
      })
      setMessage("Votre trajet a été publié.")
      form.reset()
      setDepartureCity("")
      setArrivalCity("")
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle>Informations du trajet</CardTitle></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-6">
          <FieldGroup className="grid gap-4 md:grid-cols-2">
            <Field>
              <FieldLabel htmlFor="ride-departure-city">Ville de départ</FieldLabel>
              <Select value={departureCity} onValueChange={setDepartureCity}>
                <SelectTrigger id="ride-departure-city" className="w-full"><SelectValue placeholder="Choisir une ville" /></SelectTrigger>
                <SelectContent>
                  {Object.entries(citiesByGovernorate).map(([governorate, cities]) => (
                    <SelectGroup key={`departure-${governorate}`}>
                      <SelectLabel>{governorate}</SelectLabel>
                      {cities.map((city) => <SelectItem key={city.slug} value={city.slug}>{city.name}</SelectItem>)}
                    </SelectGroup>
                  ))}
                </SelectContent>
              </Select>
              <input type="hidden" name="departureCity" value={departureCity} />
            </Field>
            <Field><FieldLabel htmlFor="ride-departure-address">Lieu précis de départ (facultatif)</FieldLabel><Input id="ride-departure-address" name="departure" maxLength={280} placeholder="Gare, quartier…" /></Field>
            <Field>
              <FieldLabel htmlFor="ride-arrival-city">Ville d&apos;arrivée</FieldLabel>
              <Select value={arrivalCity} onValueChange={setArrivalCity}>
                <SelectTrigger id="ride-arrival-city" className="w-full"><SelectValue placeholder="Choisir une ville" /></SelectTrigger>
                <SelectContent>
                  {Object.entries(citiesByGovernorate).map(([governorate, cities]) => (
                    <SelectGroup key={`arrival-${governorate}`}>
                      <SelectLabel>{governorate}</SelectLabel>
                      {cities.map((city) => <SelectItem key={city.slug} value={city.slug}>{city.name}</SelectItem>)}
                    </SelectGroup>
                  ))}
                </SelectContent>
              </Select>
              <input type="hidden" name="arrivalCity" value={arrivalCity} />
            </Field>
            <Field><FieldLabel htmlFor="ride-arrival-address">Lieu précis d&apos;arrivée (facultatif)</FieldLabel><Input id="ride-arrival-address" name="arrival" maxLength={280} placeholder="Gare, quartier…" /></Field>
            <Field><FieldLabel htmlFor="ride-departure-time">Date et heure</FieldLabel><Input id="ride-departure-time" name="date" required type="datetime-local" /></Field>
            <Field><FieldLabel htmlFor="ride-total-seats">Places passagers</FieldLabel><Input id="ride-total-seats" name="seats" required type="number" min="1" max="8" defaultValue="3" /></Field>
            <Field><FieldLabel htmlFor="ride-price">Prix par place (TND)</FieldLabel><Input id="ride-price" name="price" required type="number" min="0" step="0.01" /></Field>
            <Field><FieldLabel htmlFor="ride-waiting-time">Temps d&apos;attente (minutes)</FieldLabel><Input id="ride-waiting-time" name="waiting" required type="number" min="0" defaultValue="10" /></Field>
          </FieldGroup>
          <fieldset className="flex flex-wrap gap-5 text-sm"><legend className="mb-2 font-medium">Préférences du trajet</legend><label className="flex items-center gap-2"><input type="checkbox" name="music" className="size-4 accent-primary" /> Musique acceptée</label><label className="flex items-center gap-2"><input type="checkbox" name="smoking" defaultChecked className="size-4 accent-primary" /> Non-fumeur</label></fieldset>
          {error && <p role="alert" className="rounded-lg bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
          {message && <p role="status" className="rounded-lg bg-primary/10 p-3 text-sm text-primary"><Check className="mr-2 inline size-4" />{message}</p>}
          <Button type="submit" disabled={busy}>{busy ? <Loader2 data-icon="inline-start" className="animate-spin" /> : null}Publier le trajet</Button>
        </form>
      </CardContent>
    </Card>
  )
}
