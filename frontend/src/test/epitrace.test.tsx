import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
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
    expect(screen.getByText("Trưởng nhóm dịch tễ (CDC Đà Nẵng)")).toBeInTheDocument();
    expect(screen.getByText("Điều tra viên dịch tễ (CDC Đà Nẵng)")).toBeInTheDocument();
  });

  it("formats UTC timestamps in Asia/Ho_Chi_Minh (+07:00) and maps Vietnamese labels", () => {
    const formatted = formatVnDateTime("2026-11-20T18:00:00Z");
    expect(formatted).toContain("21/11/2026");
    expect(formatted).toContain("01:00");
    expect(CLASSIFICATION_LABELS.confirmed).toBe("Ca xác định");
    expect(CLASSIFICATION_LABELS.suspected).toBe("Ca nghi ngờ");
  });

  it("opens interactive guide modal explaining deployment model and example case MPX-0001", () => {
    render(
      <AppProvider>
        <LoginPage />
      </AppProvider>
    );
    fireEvent.click(screen.getByRole("button", { name: /Xem hướng dẫn & mô hình triển khai/i }));
    expect(screen.getByRole("dialog", { name: /Hướng dẫn sử dụng EpiTrace GIS/i })).toBeInTheDocument();
    expect(screen.getByText(/Kiến trúc Modular Monolith trên Coolify/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /2\. 4 Ví dụ theo độ phức tạp/i }));
    expect(screen.getByText(/4 Cấp độ phức tạp tăng dần/i)).toBeInTheDocument();
    expect(screen.getByText(/Mức 1 \(Cơ bản\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Mức 4 \(Toàn trình\)/i)).toBeInTheDocument();
  });
});
