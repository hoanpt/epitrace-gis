import { AlertTriangle } from "lucide-react";
import { useApp } from "@/context/AppContext";

export function DemoBanner() {
  const { demoMode } = useApp();
  if (!demoMode) return null;

  return (
    <div
      data-testid="demo-banner"
      className="flex items-center justify-center gap-2 border-b border-amber-300 bg-amber-50 px-4 py-1.5 text-xs font-semibold text-amber-900"
    >
      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
      <span>
        DEMO — CHẾ ĐỘ DỮ LIỆU TỔNG HỢP HƯ CẤU (Mọi ca bệnh, người tiếp xúc, địa điểm và tọa độ chỉ phục vụ minh họa, không phải dữ liệu bệnh nhân thật)
      </span>
    </div>
  );
}
