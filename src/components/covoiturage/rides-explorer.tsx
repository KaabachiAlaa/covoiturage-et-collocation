"use client"

import { Suspense, useState } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import useSWR from "swr"
import { ArrowLeft, CalendarDays, CarFront, Loader2, MapPin, Search, SlidersHorizontal } from "lucide-react"
import { SiteHeader } from "@/components/layout/site-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { ridesService } from "@/services/rides.service"
import { getErrorMessage } from "@/services/api-client"
import { findCityByName } from "@/lib/cities"
import type { RideSearchResult } from "@/types/ride"

interface SearchCriteria {
  from: string
  to: string
  date: string
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("fr-TN", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value))
}

async function searchRides(criteria: SearchCriteria) {
  const start = findCityByName(criteria.from)
  const end = findCityByName(criteria.to)
  if (!start || !end) throw new Error("Sélectionnez une ville tunisienne de départ et d'arrivée pour lancer la recherche.")
  return ridesService.search({
    page: 1,
    pageSize: 20,
    criteria: {
      startLatitude: start.latitude,
      startLongitude: start.longitude,
      endLatitude: end.latitude,
      endLongitude: end.longitude,
      departureTime: criteria.date ? new Date(`${criteria.date}T00:00:00`).toISOString() : undefined,
    },
  })
}

function RidesPageContent() {
  const searchParams = useSearchParams()
  const initialCriteria = {
    from: searchParams.get("depart") ?? "",
    to: searchParams.get("arrivee") ?? "",
    date: searchParams.get("date") ?? "",
  }
  const [from, setFrom] = useState(initialCriteria.from)
  const [to, setTo] = useState(initialCriteria.to)
  const [date, setDate] = useState(initialCriteria.date)
  const [criteria, setCriteria] = useState<SearchCriteria | null>(() =>
    initialCriteria.from && initialCriteria.to ? initialCriteria : null,
  )
  const { data, error, isLoading } = useSWR(
    criteria ? ["rides-search", criteria] : null,
    ([, query]) => searchRides(query),
  )
  const rides: RideSearchResult[] = data?.items ?? []

  function submitSearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCriteria({ from: from.trim(), to: to.trim(), date })
  }

  const searched = criteria !== null
  const errorMessage = error ? getErrorMessage(error) : ""

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-5 py-10 lg:px-8">
        <Link href="/" className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="size-4" /> Retour à l&apos;accueil</Link>
        <div className="mt-8 flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div><p className="text-sm font-semibold text-primary">Covoiturage</p><h1 className="mt-2 text-4xl font-semibold tracking-tight">Trouvez votre trajet</h1><p className="mt-3 text-muted-foreground">Les résultats affichés proviennent du backend Ftareqi.</p></div>
          <Button asChild><Link href="/covoiturage/publier"><CarFront data-icon="inline-start" />Publier un trajet</Link></Button>
        </div>
        <Card className="mt-8"><CardContent className="p-5">
          <form onSubmit={submitSearch} className="grid gap-4 md:grid-cols-[1fr_1fr_180px_auto]">
            <label htmlFor="ride-departure" className="text-sm font-medium">Départ<Input id="ride-departure" value={from} onChange={(event) => setFrom(event.target.value)} placeholder="Ville de départ" className="mt-2" /></label>
            <label htmlFor="ride-arrival" className="text-sm font-medium">Arrivée<Input id="ride-arrival" value={to} onChange={(event) => setTo(event.target.value)} placeholder="Ville d'arrivée" className="mt-2" /></label>
            <label htmlFor="ride-date" className="text-sm font-medium">Date<Input id="ride-date" type="date" value={date} onChange={(event) => setDate(event.target.value)} className="mt-2" /></label>
            <Button type="submit" className="mt-auto"><Search data-icon="inline-start" />Rechercher</Button>
          </form>
          <div className="mt-4 flex items-center gap-2 text-xs text-muted-foreground"><SlidersHorizontal className="size-3.5" />Recherche de trajets et de places disponibles.</div>
        </CardContent></Card>
        {isLoading && <div className="flex justify-center py-20"><Loader2 className="size-7 animate-spin text-primary" aria-label="Recherche en cours" /></div>}
        {errorMessage && <Card className="mt-8 border-destructive/30 bg-destructive/5"><CardContent className="p-5 text-sm text-destructive" role="alert">{errorMessage}</CardContent></Card>}
        {!isLoading && !errorMessage && searched && rides.length === 0 && <Card className="mt-8"><CardContent className="flex flex-col items-center p-12 text-center"><MapPin className="size-8 text-primary" /><h2 className="mt-4 text-xl font-semibold">Aucun trajet trouvé</h2><p className="mt-2 max-w-md text-sm text-muted-foreground">Aucun résultat n&apos;a été renvoyé pour ces critères. Essayez une autre date ou publiez votre trajet.</p></CardContent></Card>}
        {!searched && <div className="mt-8 rounded-3xl border border-dashed p-12 text-center text-muted-foreground">Lancez une recherche pour consulter les trajets disponibles.</div>}
        {rides.length > 0 && <div className="mt-8 grid gap-4">{rides.map((ride) => <Card key={ride.rideId}><CardContent className="flex flex-col gap-5 p-5 md:flex-row md:items-center md:justify-between"><div><div className="flex items-center gap-3 font-semibold"><span>{ride.startAddress}</span><span className="text-primary">→</span><span>{ride.endAddress}</span></div><p className="mt-2 flex items-center gap-2 text-sm text-muted-foreground"><CalendarDays className="size-4" />{formatDate(ride.departureTime)}</p><p className="mt-1 text-sm text-muted-foreground">Conducteur : {ride.driverName} · {ride.availableSeats} place(s)</p></div><div className="flex items-center gap-4"><span className="text-lg font-semibold">{ride.pricePerSeat.toFixed(2)} TND</span><Button asChild variant="outline"><Link href={`/covoiturage/${ride.rideId}`}>Voir le trajet</Link></Button></div></CardContent></Card>)}</div>}
      </main>
    </div>
  )
}

export default function RidesPage() {
  return <Suspense fallback={<div className="min-h-screen bg-background" aria-busy="true" />}><RidesPageContent /></Suspense>
}
