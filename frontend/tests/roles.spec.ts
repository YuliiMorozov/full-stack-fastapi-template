import { expect, test } from "@playwright/test"

import { firstSuperuser, firstSuperuserPassword } from "./config"
import { randomEmail, randomPassword } from "./utils/random"
import { logInUser } from "./utils/user"

test.use({ storageState: { cookies: [], origins: [] } })

test("Manager can read users and metrics until their role changes", async ({
  page,
  request,
}) => {
  const api = process.env.VITE_API_URL ?? "http://localhost:8000"
  const login = await request.post(`${api}/api/v1/login/access-token`, {
    form: { username: firstSuperuser, password: firstSuperuserPassword },
  })
  expect(login.ok()).toBeTruthy()
  const { access_token } = await login.json()
  const headers = { Authorization: `Bearer ${access_token}` }
  const email = randomEmail()
  const password = randomPassword()
  const result = await request.post(`${api}/api/v1/users/`, {
    headers,
    data: { email, password, role: "manager" },
  })
  expect(result.ok()).toBeTruthy()
  const { id } = await result.json()

  try {
    await logInUser(page, email, password)
    await page.goto("/admin")
    await expect(page.getByRole("heading", { name: "Users" })).toBeVisible()
    await expect(page.getByRole("row").filter({ hasText: email })).toBeVisible()
    await expect(page.getByRole("button", { name: "Add User" })).toHaveCount(0)

    await page.goto("/metrics")
    await expect(page.getByRole("heading", { name: "Metrics" })).toBeVisible()
    await expect(page.getByText("Active users", { exact: true })).toBeVisible()

    const demotion = await request.patch(`${api}/api/v1/users/${id}`, {
      headers,
      data: { role: "member" },
    })
    expect(demotion.ok()).toBeTruthy()
    await expect(page).toHaveURL(/\/$/, { timeout: 15_000 })
    await expect(page.getByRole("link", { name: "Metrics" })).toHaveCount(0)
    await page.goto("/admin")
    await expect(page).toHaveURL(/\/$/)
  } finally {
    const deleted = await request.delete(`${api}/api/v1/users/${id}`, {
      headers,
    })
    expect(deleted.ok()).toBeTruthy()
  }
})
