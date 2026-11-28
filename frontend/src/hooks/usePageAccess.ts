import { useQueryClient } from "@tanstack/react-query"
import { redirect } from "@tanstack/react-router"
import { isAxiosError } from "axios"
import { useEffect } from "react"

import { type UserPublic, UsersService } from "@/client"
import { queryClient } from "@/lib/queryClient"
import { currentUserKey, useCurrentUser } from "./useAuth"

type AccessRule = (user: UserPublic | undefined) => boolean

export async function checkPageAccess(allows: AccessRule) {
  try {
    const { data } = await UsersService.readUserMe()
    queryClient.setQueryData(currentUserKey, data)
    if (!allows(data)) throw redirect({ to: "/" })
  } catch (error) {
    if (isAxiosError(error) && error.response?.status === 401) {
      localStorage.removeItem("access_token")
      queryClient.clear()
      throw redirect({ to: "/login" })
    }
    throw error
  }
}

export function usePageAccess(allows: AccessRule, dataKey: string) {
  const currentUser = useCurrentUser(true)
  const queryClient = useQueryClient()
  const denied = !!currentUser.data && !allows(currentUser.data)

  useEffect(() => {
    if (denied) queryClient.removeQueries({ queryKey: [dataKey] })
  }, [dataKey, denied, queryClient])

  return { ...currentUser, denied }
}

export function useRefreshPageAccess(error: unknown, dataKey: string) {
  const forbidden = isAxiosError(error) && error.response?.status === 403
  const queryClient = useQueryClient()

  useEffect(() => {
    if (forbidden) {
      queryClient.removeQueries({ queryKey: [dataKey], type: "inactive" })
      void queryClient.invalidateQueries({ queryKey: currentUserKey })
    }
  }, [dataKey, forbidden, queryClient])

  return forbidden
}
