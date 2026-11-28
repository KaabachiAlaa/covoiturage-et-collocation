import Link from "next/link"
import { ArrowLeft, Check } from "lucide-react"
import { SiteHeader } from "@/components/layout/site-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

export default function VerificationPage() {
  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-md px-5 py-16">
        <Link href="/" className="inline-flex items-center gap-2 text-sm text-muted-foreground">
          <ArrowLeft className="size-4" /> Accueil
        </Link>
        <Card className="mt-8">
          <CardContent className="p-7 text-center">
            <div className="mx-auto flex size-12 items-center justify-center rounded-full bg-primary/10 text-primary">
              <Check className="size-6" />
            </div>
            <h1 className="mt-5 text-2xl font-semibold">Votre compte est prêt</h1>
            <p className="mt-2 text-sm text-muted-foreground">
              La vérification par SMS n&apos;est pas requise. Vous pouvez utiliser votre compte immédiatement.
            </p>
            <Button asChild className="mt-6 w-full">
              <Link href="/covoiturage">Continuer vers les trajets</Link>
            </Button>
          </CardContent>
        </Card>
      </main>
    </div>
  )
}
