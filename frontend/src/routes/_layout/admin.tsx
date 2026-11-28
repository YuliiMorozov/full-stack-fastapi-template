import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Navigate } from "@tanstack/react-router"
import type { PaginationState } from "@tanstack/react-table"
import { useEffect, useState } from "react"

import { type UserPublic, UsersService } from "@/client"
import AddUser from "@/components/Admin/AddUser"
import { columns } from "@/components/Admin/columns"
import { DataTable } from "@/components/Common/DataTable"
import PendingUsers from "@/components/Pending/PendingUsers"
import {
  checkPageAccess,
  usePageAccess,
  useRefreshPageAccess,
} from "@/hooks/usePageAccess"
import { canManageUsers, canViewUsers } from "@/lib/roles"

const usersKey = "users"

export const Route = createFileRoute("/_layout/admin")({
  component: Admin,
  beforeLoad: () => checkPageAccess(canViewUsers),
  head: () => ({
    meta: [{ title: "Users - FastAPI Template" }],
  }),
})

function UsersTable({ currentUser }: { currentUser: UserPublic }) {
  const [pagination, setPagination] = useState<PaginationState>({
    pageIndex: 0,
    pageSize: 10,
  })
  const { pageIndex, pageSize } = pagination
  const { data, error } = useQuery({
    queryKey: [usersKey, pageIndex, pageSize],
    queryFn: async ({ signal }) =>
      (
        await UsersService.readUsers({
          query: { skip: pageIndex * pageSize, limit: pageSize },
          signal,
        })
      ).data,
  })
  const forbidden = useRefreshPageAccess(error, usersKey)
  const lastPage = data
    ? Math.max(0, Math.ceil(data.count / pageSize) - 1)
    : pageIndex

  useEffect(() => {
    if (pageIndex > lastPage) setPagination({ pageIndex: lastPage, pageSize })
  }, [lastPage, pageIndex, pageSize])

  if (forbidden) return <Navigate to="/" />
  if (error) return <p role="alert">Could not load users.</p>
  if (!data) return <PendingUsers />

  return (
    <DataTable
      columns={columns}
      data={data.data.map((user) => ({
        ...user,
        isCurrentUser: currentUser.id === user.id,
      }))}
      serverPagination={{
        state: pagination,
        setPagination,
        rowCount: data.count,
      }}
    />
  )
}

function Admin() {
  const { data: user, denied, isError } = usePageAccess(canViewUsers, usersKey)
  if (denied) return <Navigate to="/" />
  if (isError) return <p role="alert">Could not check access.</p>
  if (!user) return <PendingUsers />
  const canManage = canManageUsers(user)

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Users</h1>
          <p className="text-muted-foreground">
            {canManage
              ? "Manage user accounts and permissions"
              : "View user accounts"}
          </p>
        </div>
        {canManage && <AddUser />}
      </div>
      <UsersTable currentUser={user} />
    </div>
  )
}
