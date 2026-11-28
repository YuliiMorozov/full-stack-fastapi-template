import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Navigate } from "@tanstack/react-router"

import { MetricsService } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  checkPageAccess,
  usePageAccess,
  useRefreshPageAccess,
} from "@/hooks/usePageAccess"
import { canViewMetrics, ROLE_LABELS, USER_ROLES } from "@/lib/roles"

export const Route = createFileRoute("/_layout/metrics")({
  component: Metrics,
  beforeLoad: () => checkPageAccess(canViewMetrics),
  head: () => ({
    meta: [{ title: "Metrics - FastAPI Template" }],
  }),
})

const metricsKey = "metrics"

function Metrics() {
  const {
    data: user,
    denied,
    isError,
  } = usePageAccess(canViewMetrics, metricsKey)
  const { data, error } = useQuery({
    queryKey: [metricsKey],
    queryFn: async ({ signal }) =>
      (await MetricsService.readMetrics({ signal })).data,
    enabled: canViewMetrics(user) && !isError,
  })
  const forbidden = useRefreshPageAccess(error, metricsKey)

  if (denied || forbidden) return <Navigate to="/" />
  if (isError || error) return <p role="alert">Could not load metrics.</p>
  if (!user) return null

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Metrics</h1>
        <p className="text-muted-foreground">Overview of user accounts</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Stat title="Total users" value={data?.total_users} />
        <Stat title="Active users" value={data?.active_users} />
        {USER_ROLES.map((role) => (
          <Stat
            key={role}
            title={`${ROLE_LABELS[role]}s`}
            value={data?.users_by_role[role]}
          />
        ))}
      </div>
    </div>
  )
}

function Stat({ title, value }: { title: string; value?: number }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent className="text-3xl font-bold">{value ?? "–"}</CardContent>
    </Card>
  )
}
