import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppProvider } from "@/context/AppContext";
import { DemoBanner } from "@/components/DemoBanner";
import { LoginPage } from "@/pages/LoginPage";
import { CLASSIFICATION_LABELS, formatVnDateTime } from "@/lib/format";

describe("EpiTrace GIS Vietnamese UI & Formatting", () => {
  it("renders DEMO banner clearly when running in demo mode", () => {
    render(
      <AppProvider>
        <DemoBanner />
      </AppProvider>
    );
    const banner = screen.getByTestId("demo-banner");
    expect(banner).toHaveTextContent("DEMO");
    expect(banner).toHaveTextContent("DỮ LIỆU TỔNG HỢP HƯ CẤU");
  });

  it("renders Vietnamese login page with demo quick-select accounts", () => {
    render(
      <AppProvider>
        <LoginPage />
      </AppProvider>
    );
    expect(screen.getByText("Đăng nhập hệ thống")).toBeInTheDocument();
    expect(screen.getByText("Trưởng nhóm dịch tễ (CDC TP.HCM)")).toBeInTheDocument();
    expect(screen.getByText("Điều tra viên dịch tễ (CDC TP.HCM)")).toBeInTheDocument();
  });

  it("formats UTC timestamps in Asia/Ho_Chi_Minh (+07:00) and maps Vietnamese labels", () => {
    const formatted = formatVnDateTime("2026-11-20T18:00:00Z");
    expect(formatted).toContain("21/11/2026");
    expect(formatted).toContain("01:00");
    expect(CLASSIFICATION_LABELS.confirmed).toBe("Ca xác định");
    expect(CLASSIFICATION_LABELS.suspected).toBe("Ca nghi ngờ");
  });
});
