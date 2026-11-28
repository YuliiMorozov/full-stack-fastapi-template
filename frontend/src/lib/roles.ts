import type { UserPublic, UserRole } from "@/client"

type WithRole = Pick<UserPublic, "role"> | null | undefined

export const USER_ROLES = [
  "admin",
  "manager",
  "member",
] as const satisfies readonly UserRole[]

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: "Admin",
  manager: "Manager",
  member: "Member",
}

export const canViewUsers = (user: WithRole) =>
  user?.role === "admin" || user?.role === "manager"

export const canViewMetrics = canViewUsers

export const canManageUsers = (user: WithRole) => user?.role === "admin"
