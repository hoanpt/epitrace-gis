import { test, expect } from "@playwright/test";

test("Vietnamese login, DEMO banner, and navigation smoke test", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("demo-banner")).toBeVisible();
  await expect(page.getByText("Đăng nhập hệ thống")).toBeVisible();

  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByText("Không gian GIS")).toBeVisible();
  await expect(page.getByTestId("demo-banner")).toBeVisible();

  await page.getByRole("button", { name: /Đồ thị F0..Fn/ }).click();
  await expect(page.getByText(/Đồ thị Quan hệ Dịch tễ/)).toBeVisible();

  await page.getByRole("button", { name: /Bảng điều khiển/ }).click();
  await expect(page.getByText("Bảng điều khiển Giám sát Dịch tễ")).toBeVisible();
});
