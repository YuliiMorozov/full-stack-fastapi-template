import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query"
import { isAxiosError } from "axios"

import { currentUserKey, isLoggedIn } from "@/hooks/useAuth"

const handleApiError = (error: Error) => {
  if (!isAxiosError(error) || !isLoggedIn()) return
  if (error.response?.status === 401) {
    localStorage.removeItem("access_token")
    queryClient.clear()
    window.location.assign("/login")
  } else if (error.response?.status === 403) {
    void queryClient.invalidateQueries({ queryKey: currentUserKey })
  }
}
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (attempt, error) => {
        const status = isAxiosError(error) ? error.response?.status : undefined
        return attempt < 3 && !(status && status >= 400 && status < 500)
      },
    },
  },
  queryCache: new QueryCache({
    onError: handleApiError,
  }),
  mutationCache: new MutationCache({
    onError: handleApiError,
  }),
})
