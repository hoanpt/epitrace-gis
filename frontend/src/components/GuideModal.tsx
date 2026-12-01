import { useState } from "react";
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  ClipboardList,
  Database,
  GitFork,
  Layers,
  Map,
  Radar,
  Server,
  ShieldCheck,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { Badge, Button, Card } from "@/components/ui/Primitives";

export type GuideTabTarget = "gis" | "graph" | "cases" | "analysis" | "dashboard";

interface GuideModalProps {
  open: boolean;
  onClose: () => void;
  onNavigate?: (tab: GuideTabTarget) => void;
  isAuthenticated?: boolean;
}

type SectionId =
  | "overview"
  | "example_case"
  | "gis"
  | "graph"
  | "cases"
  | "analysis"
  | "dashboard";

const SECTIONS: Array<{ id: SectionId; title: string; subtitle: string; icon: any }> = [
  { id: "overview", title: "1. Mô hình triển khai & Nguyên tắc", subtitle: "Kiến trúc Coolify, PostGIS, PII", icon: Server },
  { id: "example_case", title: "2. 4 Ví dụ theo độ phức tạp", subtitle: "Cơ bản → Trung bình → Nâng cao → Toàn trình", icon: Activity },
  { id: "gis", title: "3. Không gian GIS 3 khung", subtitle: "Bản đồ, lớp, phát lại, thẩm định", icon: Map },
  { id: "graph", title: "4. Đồ thị F0..Fn (BFS)", subtitle: "Ca gốc động, chu trình, kiểu cạnh", icon: GitFork },
  { id: "cases", title: "5. Ca bệnh & Theo dõi 21 ngày", subtitle: "Điều tra, PCR, chuyển ca", icon: ClipboardList },
  { id: "analysis", title: "6. Phân tích, Quy tắc & Kiểm toán", subtitle: "PostGIS, dự thảo vs phê duyệt", icon: Radar },
  { id: "dashboard", title: "7. Bảng điều khiển & Xuất báo cáo", subtitle: "ECharts, cảnh báo, CSV", icon: BarChart3 },
];

export function GuideModal({ open, onClose, onNavigate, isAuthenticated = false }: GuideModalProps) {
  const { selectEntity, selectedOutbreakId, hasPermission } = useApp();
  const [section, setSection] = useState<SectionId>("overview");
  const [applyingCase, setApplyingCase] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  if (!open) return null;

  const applyExampleCaseAndGo = async (targetTab: GuideTabTarget, caseCode = "MPX-0001") => {
    if (!isAuthenticated || !onNavigate) return;
    setApplyingCase(true);
    setFeedback(null);
    try {
      const cases = await api.getCases(selectedOutbreakId ? { outbreak_id: selectedOutbreakId } : undefined);
      const found = cases.find((c: any) => c.case_code === caseCode) || cases[0];
      if (found) {
        selectEntity(found.person_id, found.id);
        setFeedback(`Đã chọn ca ví dụ ${found.case_code} (${found.person_display_name}).`);
      }
      if (targetTab === "gis" && !hasPermission("gis:read")) {
        onNavigate("dashboard");
      } else {
        onNavigate(targetTab);
      }
      onClose();
    } catch {
      setFeedback("Không thể tải ca ví dụ với quyền tài khoản hiện tại.");
    } finally {
      setApplyingCase(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Hướng dẫn sử dụng EpiTrace GIS"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-3 sm:p-6 backdrop-blur-sm"
    >
      <div className="flex h-[90vh] w-full max-w-6xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 bg-teal-800 px-5 py-3.5 text-white">
          <div className="flex items-center gap-2.5">
            <BookOpen className="h-5 w-5 text-teal-200" />
            <div>
              <h2 className="text-base font-bold">Hướng dẫn sử dụng &amp; Mô hình triển khai EpiTrace GIS</h2>
              <p className="text-xs text-teal-100">
                Giải thích từng chức năng, từng nút bấm trên giao diện kèm ca bệnh ví dụ MPX-0001
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hướng dẫn"
            className="rounded-md p-1.5 text-teal-100 hover:bg-teal-700 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex flex-1 overflow-hidden flex-col md:flex-row">
          {/* Sidebar */}
          <aside className="w-full md:w-72 max-h-44 md:max-h-none border-b md:border-b-0 md:border-r border-slate-200 bg-slate-50 p-3 overflow-y-auto shrink-0">
            <div className="space-y-1">
              {SECTIONS.map((s) => {
                const Icon = s.icon;
                const active = section === s.id;
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setSection(s.id)}
                    className={`w-full rounded-lg border px-3 py-2.5 text-left transition ${
                      active
                        ? "border-teal-600 bg-teal-50 text-teal-900 shadow-sm"
                        : "border-transparent hover:bg-white hover:border-slate-200 text-slate-700"
                    }`}
                  >
                    <div className="flex items-center gap-2 text-xs font-bold">
                      <Icon className={`h-4 w-4 shrink-0 ${active ? "text-teal-700" : "text-slate-500"}`} />
                      <span>{s.title}</span>
                    </div>
                    <div className="mt-0.5 pl-6 text-[11px] text-slate-500">{s.subtitle}</div>
                  </button>
                );
              })}
            </div>
          </aside>

          {/* Main Guide Content */}
          <main className="flex-1 overflow-y-auto p-5 sm:p-6 space-y-5 text-sm text-slate-800">
            {feedback && (
              <div className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                {feedback}
              </div>
            )}

            {section === "overview" && (
              <div className="space-y-4">
                <div>
                  <Badge className="bg-teal-100 text-teal-800 border-teal-300">Kiến trúc Modular Monolith trên Coolify</Badge>
                  <h3 className="mt-2 text-lg font-bold text-slate-900">1. Mô hình triển khai hệ thống</h3>
                  <p className="mt-1 text-xs text-slate-600 leading-relaxed">
                    EpiTrace GIS được đóng gói thành 3 container Docker Compose chạy phối hợp trên Coolify, đảm bảo giao dịch ACID,
                    tách dữ liệu định danh cá nhân (PII) và bảo mật bản đồ.
                  </p>
                </div>

                {/* Visual Deployment Architecture Diagram */}
                <div className="grid gap-3 md:grid-cols-3">
                  <Card className="p-3.5 border-teal-200 bg-teal-50/40 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-teal-900">
                      <Layers className="h-4 w-4" /> Lớp 1: Frontend (Nginx :80)
                    </div>
                    <ul className="text-xs text-slate-700 space-y-1 list-disc pl-4">
                      <li>React + TypeScript + Tailwind CSS.</li>
                      <li><b>MapLibre GL JS</b>: bản đồ lưới <code>offline-grid</code> mặc định, không gửi địa chỉ bệnh nhân ra dịch vụ ngoài.</li>
                      <li><b>Cytoscape.js</b> &amp; <b>Apache ECharts</b>: đồ thị BFS và biểu đồ đường cong dịch.</li>
                      <li>Nginx chuyển tiếp mọi API <code>/api/*</code> nội bộ tới <code>backend:8000</code>.</li>
                    </ul>
                  </Card>

                  <Card className="p-3.5 border-slate-300 bg-slate-50 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                      <Server className="h-4 w-4" /> Lớp 2: Backend (FastAPI :8000)
                    </div>
                    <ul className="text-xs text-slate-700 space-y-1 list-disc pl-4">
                      <li>Monolith mô-đun Python: Auth/RBAC, Quy tắc bệnh, Ca bệnh, Phơi nhiễm, GIS, BFS, Phân tích không gian-thời gian.</li>
                      <li>Kiểm soát truy cập theo <b>vai trò + cây đơn vị</b> (<code>organization_id</code>).</li>
                      <li>Chuẩn hóa múi giờ <b>Asia/Ho_Chi_Minh (UTC+07:00)</b> và ghi <code>audit_logs</code>.</li>
                    </ul>
                  </Card>

                  <Card className="p-3.5 border-indigo-200 bg-indigo-50/40 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-900">
                      <Database className="h-4 w-4" /> Lớp 3: PostgreSQL 16 + PostGIS 3.4
                    </div>
                    <ul className="text-xs text-slate-700 space-y-1 list-disc pl-4">
                      <li><b>Schema <code>public</code>:</b> 23 bảng nghiệp vụ phi định danh trực tiếp + chỉ mục không gian <code>GIST</code>.</li>
                      <li><b>Schema <code>pii</code>:</b> bảng <code>pii.person_identities</code> tách riêng họ tên, CCCD/SĐT (mã hóa Fernet).</li>
                      <li>Migration tự động qua Alembic + Seed dữ liệu DEMO khi bật <code>SEED_DEMO_DATA=true</code>.</li>
                    </ul>
                  </Card>
                </div>

                <Card className="p-4 border-amber-200 bg-amber-50/60 space-y-2">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
                    <ShieldCheck className="h-4 w-4" /> Nguyên tắc dịch tễ bắt buộc (QĐ 2265/QĐ-BYT &amp; WHO 2024/2025)
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2 text-xs text-slate-700">
                    <div>• <b>F0, F1, F2..Fn là bậc đồ thị động:</b> Tính bằng BFS từ ca gốc đang chọn, không lưu cứng trên hồ sơ người và không đồng nghĩa thế hệ lây truyền.</div>
                    <div>• <b>GIS chỉ gợi ý ứng viên:</b> Trùng lặp vị trí/thời gian không tự kết luận lây nhiễm hoặc tiếp xúc gần; bắt buộc phải qua điều tra viên thẩm định.</div>
                    <div>• <b>Tách người &amp; đợt bệnh:</b> Một người có thể nhiều lần phơi nhiễm, chuyển từ người tiếp xúc thành ca bệnh mà vẫn giữ nguyên liên kết cũ.</div>
                    <div>• <b>Quy tắc có phiên bản:</b> Quy tắc <code>draft</code> không thể vận hành trước khi trưởng nhóm phê duyệt (<code>approved</code>).</div>
                  </div>
                </Card>
              </div>
            )}

            {section === "example_case" && (
              <div className="space-y-4">
                <div>
                  <Badge className="bg-red-100 text-red-800 border-red-300">4 Cấp độ phức tạp tăng dần</Badge>
                  <h3 className="mt-1.5 text-lg font-bold text-slate-900">
                    2. Ví dụ ca bệnh giả định theo từng độ phức tạp
                  </h3>
                  <p className="mt-1 text-xs text-slate-600 leading-relaxed">
                    Chọn từng cấp độ từ đơn giản đến phức tạp toàn trình để thấy rõ cách các ràng buộc dịch tễ, PostGIS, đồ thị BFS và phân quyền vận hành trên dữ liệu DEMO.
                  </p>
                </div>

                <div className="space-y-3 text-xs">
                  <Card className="p-3.5 border-emerald-200 bg-emerald-50/30 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-bold text-emerald-900">
                        Mức 1 (Cơ bản) — Đơn chuỗi 1-1 &amp; Lộ trình báo cáo vs suy diễn (MPX-0001)
                      </div>
                      {isAuthenticated && (
                        <Button size="sm" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("gis", "MPX-0001")}>
                          Mở MPX-0001 trên GIS <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      )}
                    </div>
                    <p className="text-slate-700">
                      <b>Tình huống:</b> Ca chỉ điểm <b>MPX-0001</b> đi 4 điểm (<code>DD-0001 → DD-0002 → DD-0003 → DD-0005</code>) và tiếp xúc trực tiếp với <b>MPX-0002</b>.
                    </p>
                    <p className="text-slate-600">
                      <b>Hệ thống vận hành:</b> Vẽ 3 đoạn đầu nét liền (<code>Báo cáo</code>), đoạn cuối nét đứt tím (<code>Suy diễn</code>); trên đồ thị BFS gán <code>MPX-0001 = F0</code>, <code>MPX-0002 = F1</code>; khi xác minh tiếp xúc tạo hạn theo dõi đúng 21 ngày theo <code>Asia/Ho_Chi_Minh</code>.
                    </p>
                  </Card>

                  <Card className="p-3.5 border-sky-200 bg-sky-50/30 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-bold text-sky-900">
                        Mức 2 (Trung bình) — Sự kiện chung, Đa nguồn &amp; Phơi nhiễm lặp lại (MPX-0003 / NG-0013)
                      </div>
                      {isAuthenticated && (
                        <Button size="sm" variant="outline" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("cases", "MPX-0003")}>
                          Mở MPX-0003 &amp; Theo dõi <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      )}
                    </div>
                    <p className="text-slate-700">
                      <b>Tình huống:</b> Hội thảo Cầu Rồng (<code>SK-0001</code>) kết nối nhiều người (<code>MPX-0001</code>, <code>MPX-0003</code>, <code>MPX-0004</code>, <code>NG-0013</code>). Sau đó <b>NG-0013</b> phơi nhiễm thêm lần 2 với <b>MPX-0003</b> muộn hơn 12 ngày.
                    </p>
                    <p className="text-slate-600">
                      <b>Hệ thống vận hành:</b> Một người giữ đồng thời nhiều bản ghi <code>exposures</code> không ghi đè; khi xác minh phơi nhiễm mới muộn hơn, hệ thống <b>tự đặt lại hạn 21 ngày</b> tính từ mốc mới và ghi <code>FOLLOWUP_DEADLINE_RECALCULATED</code> vào nhật ký kiểm toán. Kèm phát hiện 2 cặp nghi trùng lặp ở tab <i>Trùng lặp</i>.
                    </p>
                  </Card>

                  <Card className="p-3.5 border-amber-200 bg-amber-50/40 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-bold text-amber-900">
                        Mức 3 (Nâng cao) — Chu trình, Chưa rõ nguồn, Khác phòng &amp; Thiếu giờ (MPX-0007 / MPX-0011 / NG-0022)
                      </div>
                      {isAuthenticated && (
                        <Button size="sm" variant="outline" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("analysis", "MPX-0007")}>
                          Xem Phân tích PostGIS <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      )}
                    </div>
                    <p className="text-slate-700">
                      <b>Tình huống:</b> Quan hệ tạo chu trình <code>MPX-0001 → MPX-0003 → MPX-0005 → MPX-0001</code> (chiều chưa rõ); <b>MPX-0007</b> chưa tìm ra nguồn lây; <b>MPX-0011</b> đến cùng khách sạn <code>DD-0007</code> nhưng khác tầng/phòng; <b>NG-0022</b> đến quán cà phê nhưng chỉ nhớ ngày (<code>day_only</code>).
                    </p>
                    <p className="text-slate-600">
                      <b>Hệ thống vận hành:</b> BFS duyệt chu trình không lặp vô hạn; PostGIS báo <code>sublocation_conflict</code> và lưu quyết định <code>Từ chối</code> kèm lý do; trường hợp thiếu giờ <code>NG-0022</code> buộc trả về <code>Chưa chắc chắn (uncertain)</code> thay vì kết luận âm/dương tính tự động.
                    </p>
                  </Card>

                  <Card className="p-3.5 border-purple-200 bg-purple-50/40 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-bold text-purple-900">
                        Mức 4 (Toàn trình) — Leo thang triệu chứng, Chuyển tiếp xúc thành Ca &amp; Cách ly đơn vị (MPX-0006)
                      </div>
                      {isAuthenticated && (
                        <Button size="sm" variant="secondary" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("graph", "MPX-0006")}>
                          Đặt MPX-0006 làm F0 <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      )}
                    </div>
                    <p className="text-slate-700">
                      <b>Tình huống:</b> Người tiếp xúc sốt <code>≥ 38.5°C</code> được chuyển thành ca xác định <b>MPX-0006</b>; đồng thời có ca <b>MPX-0012</b> thuộc cụm giám sát độc lập Hòa Vang (<code>ORG-HV</code>, Đà Nẵng) nằm ngoài phạm vi CDC Đà Nẵng (<code>ORG-DN</code>).
                    </p>
                    <p className="text-slate-600">
                      <b>Hệ thống vận hành:</b> Bật cờ leo thang + cảnh báo khẩn; chuyển đổi sang ca bệnh nhưng <b>bảo toàn nguyên vẹn mọi liên kết phơi nhiễm cũ</b>; khi chọn <b>MPX-0006</b> làm F0 mới trên đồ thị, toàn bộ bậc F1..Fn tự đảo lại động. Mọi truy cập chéo đơn vị hoặc xuất linelist trái quyền bị chặn <code>403</code> và ghi <code>audit_logs</code>.
                    </p>
                  </Card>
                </div>
              </div>
            )}

            {section === "gis" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-lg font-bold text-slate-900">3. Không gian GIS 3 khung (Đồng bộ Bản đồ – Hồ sơ – Dòng thời gian)</h3>
                    <p className="text-xs text-slate-500">Màn hình chính phục vụ điều tra viên đối chiếu vị trí địa lý và thẩm định phơi nhiễm.</p>
                  </div>
                  {isAuthenticated && (
                    <Button size="sm" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("gis", "MPX-0001")}>
                      Mở GIS với ca MPX-0001 <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>

                <div className="space-y-2.5 text-xs">
                  <Card className="p-3.5 space-y-1.5">
                    <div className="font-bold text-slate-900">Khung Trái — Danh bạ Ca bệnh &amp; Người tiếp xúc</div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-700">
                      <li><b>3 ô chọn lọc (Bệnh / Địa bàn / Ổ dịch):</b> Lọc danh sách và điểm trên bản đồ theo bệnh (Mpox), quận/huyện và ổ dịch đang theo dõi.</li>
                      <li><b>Ô tìm kiếm &amp; nút <code>Tất cả / Ca bệnh / Tiếp xúc</code>:</b> Gõ <code>MPX-0001</code> hoặc <code>NG-0021</code> để tìm nhanh; bấm vào dòng bất kỳ sẽ đồng bộ ngay sang Khung Phải và trang Đồ thị.</li>
                    </ul>
                  </Card>

                  <Card className="p-3.5 space-y-1.5">
                    <div className="font-bold text-slate-900">Khung Giữa — Bản đồ tương tác MapLibre GL JS</div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-700">
                      <li><b>7 ô tích Lớp bản đồ (<code>Ca bệnh</code>, <code>Tiếp xúc</code>, <code>Điểm phơi nhiễm</code>, <code>Sự kiện</code>, <code>Chuỗi di chuyển</code>, <code>Bản đồ nhiệt</code>, <code>Ranh giới</code>):</b> Bật/tắt từng lớp GeoJSON độc lập. Đường nét liền xanh là lộ trình đã báo cáo, đường nét đứt tím là lộ trình suy diễn.</li>
                      <li><b>Nút <code>Chọn điểm thủ công</code>:</b> Bật chế độ chấm trực tiếp lên bản đồ để lấy vĩ độ/kinh độ và nhấn <code>Lưu địa điểm nội bộ</code> (không gửi địa chỉ bệnh nhân ra dịch vụ bản đồ ngoài).</li>
                      <li><b>Nút <code>Phát dòng thời gian</code> &amp; Thanh trượt <code>Ngày +0..21</code>:</b> Tua tiến trình xuất hiện các điểm đến theo từng ngày trong cửa sổ 21 ngày.</li>
                    </ul>
                  </Card>

                  <Card className="p-3.5 space-y-1.5">
                    <div className="font-bold text-slate-900">Khung Phải — Hồ sơ chi tiết &amp; Thẩm định phơi nhiễm</div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-700">
                      <li><b>Dòng thời gian di chuyển:</b> Liệt kê từng lượt đến của <code>MPX-0001</code> kèm nhãn <code>Báo cáo</code> / <code>Suy diễn</code> và độ chính xác thời gian.</li>
                      <li><b>Nút <code>Xác minh</code> / <code>Chưa rõ</code> / <code>Từ chối</code>:</b> Thử chọn <code>NG-0021</code> để thấy ứng viên phơi nhiễm tại Phòng khám Sông Hàn đang chờ duyệt; khi bấm <code>Xác minh</code>, hệ thống tự động tạo/cập nhật theo dõi 21 ngày; khi bấm <code>Từ chối</code>, bắt buộc nhập lý do.</li>
                    </ul>
                  </Card>
                </div>
              </div>
            )}

            {section === "graph" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-lg font-bold text-slate-900">4. Đồ thị Quan hệ Dịch tễ F0..Fn (Cytoscape.js)</h3>
                    <p className="text-xs text-slate-500">Minh họa khoảng cách BFS động, đa nguồn phơi nhiễm, chu trình và sự kiện chung.</p>
                  </div>
                  {isAuthenticated && (
                    <Button size="sm" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("graph", "MPX-0001")}>
                      Mở Đồ thị với gốc MPX-0001 <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>

                <Card className="p-3.5 text-xs space-y-2">
                  <div className="font-bold text-slate-900">Giải thích các nút &amp; bộ điều khiển trên thanh công cụ</div>
                  <ul className="list-disc pl-4 space-y-1 text-slate-700">
                    <li><b>Danh sách <code>Ca gốc (F0)</code>:</b> Chọn <code>MPX-0001</code> làm F0 → <code>MPX-0003</code> là F1, <code>MPX-0005</code> là F2. Thử đổi sang <code>MPX-0003</code> làm F0, cấp F của toàn đồ thị sẽ tự tính lại ngay lập tức (chứng minh F0..Fn không phải nhãn cố định).</li>
                    <li><b>Thanh trượt <code>Độ sâu Fn (1..6)</code>:</b> Giới hạn số bước duyệt BFS từ F0 (thuật toán tự xử lý chu trình <code>MPX-0001 ↔ MPX-0003 ↔ MPX-0005</code> mà không lặp vô tận).</li>
                    <li><b>Bộ lọc trạng thái cạnh:</b> Lọc hiển thị <code>Tất cả trạng thái</code>, <code>Chỉ cạnh đã xác minh</code>, <code>Xác minh + Chờ thẩm định</code> hoặc <code>Chỉ cạnh đã từ chối</code>.</li>
                    <li><b>Nhấp vào nút bất kỳ trên đồ thị:</b> Đồng bộ chọn người/ca bệnh đó sang Khung GIS và trang Ca bệnh.</li>
                  </ul>
                </Card>
              </div>
            )}

            {section === "cases" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-lg font-bold text-slate-900">5. Quản lý Ca bệnh, Phiếu điều tra, Xét nghiệm &amp; Theo dõi 21 ngày</h3>
                    <p className="text-xs text-slate-500">Nghiệp vụ điều tra lâm sàng, theo dõi triệu chứng hằng ngày và chuyển đổi ca.</p>
                  </div>
                  {isAuthenticated && (
                    <Button size="sm" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("cases", "MPX-0001")}>
                      Mở trang Ca bệnh với MPX-0001 <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>

                <div className="grid gap-3 md:grid-cols-2 text-xs">
                  <Card className="p-3.5 space-y-1.5">
                    <div className="font-bold text-slate-900">Tab <code>Ca bệnh</code></div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-700">
                      <li><b>Nút <code>Cập nhật phân loại</code>:</b> Đổi giữa Nghi ngờ / Có thể / Xác định / Loại trừ kèm lý do; mọi thay đổi lưu vào <i>Lịch sử phân loại</i> và gắn ID phiên bản quy tắc.</li>
                      <li><b>Nút <code>Lưu phiếu điều tra</code>:</b> Ghi nhận triệu chứng, tiền sử đi lại và ô tích <code>Đánh dấu ca chưa rõ nguồn lây</code> (xem mẫu ở ca <code>MPX-0007</code>).</li>
                      <li><b>Nút <code>Lưu kết quả PCR</code>:</b> Nhập mã mẫu, kết quả Dương tính/Âm tính và giá trị Ct (yêu cầu quyền <code>lab:write</code>).</li>
                    </ul>
                  </Card>

                  <Card className="p-3.5 space-y-1.5">
                    <div className="font-bold text-slate-900">Tab <code>Theo dõi tiếp xúc</code> &amp; <code>Trùng lặp</code></div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-700">
                      <li><b>Nút <code>Ghi nhận ngày</code>:</b> Nhập nhiệt độ &amp; triệu chứng hằng ngày. Nếu sốt ≥ 38,5°C hoặc có triệu chứng, hệ thống tự bật cờ <b>Leo thang</b> và tạo cảnh báo khẩn + nhiệm vụ khám sàng lọc.</li>
                      <li><b>Nút <code>Chuyển thành ca</code>:</b> Chuyển một người tiếp xúc sang ca bệnh mới nhưng <b>bảo toàn nguyên vẹn</b> toàn bộ quan hệ phơi nhiễm trước đó (xem mẫu ở <code>MPX-0006</code>).</li>
                      <li><b>Tab <code>Trùng lặp</code>:</b> Liệt kê các cặp hồ sơ nghi trùng lặp (2 cặp DEMO) để điều tra viên rà soát.</li>
                    </ul>
                  </Card>
                </div>
              </div>
            )}

            {section === "analysis" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-lg font-bold text-slate-900">6. Phân tích Không gian-Thời gian, Quy tắc Bệnh &amp; Kiểm toán</h3>
                    <p className="text-xs text-slate-500">Đối chiếu PostGIS, quản trị phiên bản quy tắc và truy vết nhật ký kiểm toán.</p>
                  </div>
                  {isAuthenticated && (
                    <Button size="sm" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("analysis", "MPX-0001")}>
                      Mở Phân tích &amp; Quy tắc <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>

                <Card className="p-3.5 text-xs space-y-2">
                  <ul className="list-disc pl-4 space-y-1.5 text-slate-700">
                    <li><b>Nút <code>Chạy đối chiếu PostGIS</code>:</b> Quét các cặp ca bệnh – người đến cùng địa điểm trong bán kính (mặc định 100m) + cửa sổ tồn lưu bề mặt (24 giờ). Kết quả luôn giải thích rõ lý do, đánh dấu <code>Chưa chắc chắn</code> nếu thiếu giờ chính xác (<code>NG-0022</code>), hoặc <code>Đã từ chối trước đó</code> nếu khác phòng (<code>MPX-0011</code>).</li>
                    <li><b>Nút <code>Lưu ứng viên chờ duyệt</code>:</b> Ghi nhận các ứng viên mới vào danh sách phơi nhiễm ở trạng thái <code>pending_review</code> / <code>uncertain</code> để thẩm định ở màn hình GIS.</li>
                    <li><b>Tab <code>Quy tắc bệnh</code> &amp; nút <code>Phê duyệt áp dụng vận hành</code>:</b> Hiển thị rõ nguồn tham chiếu (<code>VN-2265</code>, <code>WHO-MPOX-2024</code>, <code>WHO-CT-2025</code>). Chỉ trưởng nhóm dịch tễ mới thấy nút phê duyệt chuyển quy tắc từ <code>Dự thảo</code> sang <code>Đã phê duyệt</code>.</li>
                    <li><b>Tab <code>Nhật ký kiểm toán</code>:</b> Ghi lại toàn bộ thao tác chuyên môn và các lần cố tình truy cập trái đơn vị hoặc xuất dữ liệu trái phép (<code>EXPORT_DENIED</code>, <code>MAP_ACCESS_DENIED</code>).</li>
                  </ul>
                </Card>
              </div>
            )}

            {section === "dashboard" && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-lg font-bold text-slate-900">7. Bảng điều khiển Tổng hợp &amp; Xuất báo cáo</h3>
                    <p className="text-xs text-slate-500">Dữ liệu phi định danh tách biệt hoàn toàn khỏi schema PII.</p>
                  </div>
                  {isAuthenticated && (
                    <Button size="sm" disabled={applyingCase} onClick={() => applyExampleCaseAndGo("dashboard", "MPX-0001")}>
                      Mở Bảng điều khiển <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>

                <Card className="p-3.5 text-xs space-y-2">
                  <ul className="list-disc pl-4 space-y-1.5 text-slate-700">
                    <li><b>Biểu đồ Apache ECharts:</b> Đường cong dịch theo ngày khởi phát (múi giờ <code>Asia/Ho_Chi_Minh</code>) và phân bố ca theo địa bàn hành chính.</li>
                    <li><b>Nút <code>Xuất tổng hợp (CSV)</code> &amp; <code>Xuất danh sách ca phi định danh</code>:</b> Tài khoản Giám sát (<code>giam_sat_dn</code>) chỉ xuất được báo cáo tổng hợp; nếu cố gọi API xuất linelist chi tiết sẽ bị chặn <code>403 Forbidden</code> và ghi nhật ký kiểm toán.</li>
                    <li><b>Nút <code>Đã tiếp nhận</code> (Cảnh báo) &amp; <code>Hoàn tất</code> (Nhiệm vụ):</b> Điều phối xử lý cảnh báo người tiếp xúc sốt 38.7°C (<code>NG-0015</code>) và nhiệm vụ điều tra ca chưa rõ nguồn (<code>MPX-0007</code>).</li>
                  </ul>
                </Card>
              </div>
            )}
          </main>
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-5 py-2.5 text-xs text-slate-600">
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="h-4 w-4 text-teal-700" />
            <span>Mọi số liệu DEMO hoàn toàn hư cấu — phục vụ đào tạo &amp; kiểm thử quy trình.</span>
          </div>
          <Button size="sm" variant="outline" onClick={onClose}>
            Đóng hướng dẫn
          </Button>
        </div>
      </div>
    </div>
  );
}
