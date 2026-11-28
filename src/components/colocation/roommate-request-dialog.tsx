"use client"

import { useState } from "react"
import Link from "next/link"
import { toast } from "sonner"
import { Loader2 } from "lucide-react"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldLabel } from "@/components/ui/field"
import { Textarea } from "@/components/ui/textarea"
import { colocationsService } from "@/services/colocations.service"
import { getErrorMessage } from "@/services/api-client"
import type { RoommateProfile } from "@/types/colocation"

export function RoommateRequestDialog({
  profile,
  isAuthenticated,
  onClose,
  onSubmitted,
}: {
  profile: RoommateProfile | null
  isAuthenticated: boolean
  onClose: () => void
  onSubmitted: () => void
}) {
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!profile) return
    setBusy(true)
    setError("")
    try {
      await colocationsService.sendRoommateRequest(profile.userId, message.trim())
      toast.success("Votre demande de contact a été envoyée.")
      onSubmitted()
      onClose()
    } catch (reason) {
      setError(getErrorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={Boolean(profile)} onOpenChange={(open) => { if (!open) onClose() }}>
      <DialogContent className="sm:max-w-lg">
        {profile && <>
          <DialogHeader><DialogTitle>Contacter {profile.fullName}</DialogTitle><DialogDescription>{profile.city} · budget {profile.minMonthlyBudget}–{profile.maxMonthlyBudget} TND / mois</DialogDescription></DialogHeader>
          {profile.bio && <p className="text-sm leading-6 text-muted-foreground">{profile.bio}</p>}
          {isAuthenticated ? <form onSubmit={submit} className="flex flex-col gap-4"><Field><FieldLabel htmlFor="roommate-request-message">Votre message</FieldLabel><Textarea id="roommate-request-message" required maxLength={2000} rows={4} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Présentez-vous et proposez un premier échange." /></Field>{error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}<DialogFooter><Button type="button" variant="outline" onClick={onClose}>Annuler</Button><Button type="submit" disabled={busy}>{busy && <Loader2 data-icon="inline-start" className="animate-spin" />}Envoyer le message</Button></DialogFooter></form> : <div className="flex flex-col gap-3"><Alert><AlertDescription>Connectez-vous pour contacter ce profil.</AlertDescription></Alert><Button asChild><Link href="/connexion">Se connecter</Link></Button></div>}
        </>}
      </DialogContent>
    </Dialog>
  )
}
