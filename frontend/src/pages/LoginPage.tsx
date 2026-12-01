import React, { useState } from "react";
import { ShieldCheck, Activity, Lock, BookOpen } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { DemoBanner } from "@/components/DemoBanner";
import { GuideModal } from "@/components/GuideModal";
import { Button, Card } from "@/components/ui/Primitives";

const DEMO_ACCOUNTS = [
  { username: "truongnhom_dn", label: "Trưởng nhóm dịch tễ (CDC Đà Nẵng)", role: "Phê duyệt quy tắc & thẩm định" },
  { username: "dieutravien_dn", label: "Điều tra viên dịch tễ (CDC Đà Nẵng)", role: "Điều tra ca, GIS & theo dõi 21 ngày" },
  { username: "xetnghiem_dn", label: "Cán bộ xét nghiệm (CDC Đà Nẵng)", role: "Nhập kết quả Real-time PCR" },
  { username: "giam_sat_dn", label: "Giám sát tổng hợp (CDC Đà Nẵng)", role: "Chỉ xem Dashboard phi định danh" },
  { username: "dieutravien_hv", label: "Điều tra viên (TTYT Hòa Vang - ĐN)", role: "Kiểm thử phân tách đơn vị" },
  { username: "admin", label: "Quản trị hệ thống (Sở Y tế ĐN)", role: "Toàn quyền & Nhật ký kiểm toán" },
];

export function LoginPage() {
  const { loginWithCredentials } = useApp();
  const [username, setUsername] = useState("truongnhom_dn");
  const [password, setPassword] = useState("Demo@12345");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginWithCredentials(username, password);
    } catch (err: any) {
      setError(err?.message || "Đăng nhập thất bại.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-100 flex flex-col">
      <DemoBanner />
      <div className="flex flex-1 items-center justify-center p-6">
        <div className="grid w-full max-w-4xl gap-6 md:grid-cols-2">
          <Card className="p-6 flex flex-col justify-between bg-slate-900 text-white border-slate-800">
            <div>
              <div className="flex items-center gap-2.5 text-teal-400">
                <Activity className="h-7 w-7" />
                <span className="text-xl font-bold tracking-tight">EpiTrace GIS</span>
              </div>
              <h1 className="mt-4 text-2xl font-bold leading-snug">
                Hệ thống Điều tra Ca bệnh, Truy vết Tiếp xúc &amp; Giám sát Dịch tễ GIS
              </h1>
              <p className="mt-3 text-sm text-slate-300 leading-relaxed">
                Thiết kế theo hướng dẫn Bộ Y tế Việt Nam (Quyết định 2265/QĐ-BYT) và WHO (Mpox 11/2024, Contact Tracing 2025, Go.Data).
              </p>
              <div className="mt-6 space-y-3 text-xs text-slate-300">
                <div className="flex items-start gap-2">
                  <ShieldCheck className="h-4 w-4 text-teal-400 shrink-0 mt-0.5" />
                  <span>Phân tách danh tính cá nhân (PII) khỏi dữ liệu phân tích và bảng điều khiển.</span>
                </div>
                <div className="flex items-start gap-2">
                  <Lock className="h-4 w-4 text-teal-400 shrink-0 mt-0.5" />
                  <span>Không tự động khẳng định lây truyền qua bản đồ; mọi ứng viên phơi nhiễm cần điều tra viên thẩm định.</span>
                </div>
              </div>
            </div>
            <div className="mt-6 space-y-3">
              <div className="rounded-md bg-slate-800/80 p-3 text-xs text-slate-300">
                <div className="font-semibold text-amber-300">Múi giờ chuẩn hệ thống:</div>
                <div>Asia/Ho_Chi_Minh (UTC+07:00) · Bệnh thí điểm: Đậu mùa khỉ (Mpox)</div>
              </div>
              <Button
                type="button"
                variant="outline"
                onClick={() => setGuideOpen(true)}
                className="w-full border-teal-500/60 bg-teal-950/50 text-teal-200 hover:bg-teal-900 hover:text-white"
              >
                <BookOpen className="h-4 w-4" /> Xem hướng dẫn &amp; mô hình triển khai
              </Button>
            </div>
          </Card>

          <Card className="p-6">
            <h2 className="text-lg font-bold text-slate-900">Đăng nhập hệ thống</h2>
            <p className="mt-1 text-xs text-slate-500">
              Chọn nhanh tài khoản DEMO bên dưới hoặc nhập thông tin được cấp.
            </p>

            <form onSubmit={handleSubmit} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Tên đăng nhập</label>
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Mật khẩu</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none focus:ring-1 focus:ring-teal-600"
                  required
                />
              </div>

              {error && (
                <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? "Đang xác thực..." : "Đăng nhập"}
              </Button>
            </form>

            <div className="mt-5 border-t border-slate-200 pt-4">
              <div className="text-xs font-semibold text-slate-700 mb-2">
                Tài khoản DEMO nhanh (Mật khẩu: <code className="font-mono bg-slate-100 px-1">Demo@12345</code>):
              </div>
              <div className="grid grid-cols-1 gap-1.5 max-h-48 overflow-y-auto pr-1">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.username}
                    type="button"
                    onClick={() => {
                      setUsername(acc.username);
                      setPassword("Demo@12345");
                    }}
                    className={`flex items-center justify-between rounded border px-2.5 py-1.5 text-left text-xs transition ${
                      username === acc.username
                        ? "border-teal-600 bg-teal-50 text-teal-900"
                        : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <div>
                      <div className="font-semibold">{acc.label}</div>
                      <div className="text-[11px] text-slate-500">{acc.role}</div>
                    </div>
                    <span className="font-mono text-[11px] text-slate-600">{acc.username}</span>
                  </button>
                ))}
              </div>
            </div>
          </Card>
        </div>
      </div>
      <GuideModal open={guideOpen} onClose={() => setGuideOpen(false)} isAuthenticated={false} />
    </div>
  );
}
