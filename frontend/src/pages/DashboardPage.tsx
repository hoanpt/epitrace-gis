import { useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import { AlertCircle, CheckCircle2, Download, ShieldAlert, Users, Activity } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { formatVnDateTime } from "@/lib/format";
import { Badge, Button, Card } from "@/components/ui/Primitives";

export function DashboardPage() {
  const { selectedOutbreakId, hasPermission } = useApp();
  const [summary, setSummary] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const epiChartRef = useRef<HTMLDivElement>(null);
  const areaChartRef = useRef<HTMLDivElement>(null);

  const loadData = async () => {
    try {
      const [sum, al, tk] = await Promise.all([
        api.getDashboardSummary(selectedOutbreakId || undefined),
        api.getAlerts(selectedOutbreakId || undefined),
        api.getTasks(selectedOutbreakId || undefined),
      ]);
      setSummary(sum);
      setAlerts(al);
      setTasks(tk);
      setError(null);
    } catch (e: any) {
      setError(e?.message || "Không thể tải bảng điều khiển.");
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedOutbreakId]);

  useEffect(() => {
    if (!summary || !epiChartRef.current) return;
    const chart = echarts.init(epiChartRef.current);
    const dates = summary.epi_curve.map((d: any) => d.date);
    chart.setOption({
      tooltip: { trigger: "axis" },
      legend: { data: ["Ca xác định", "Ca có thể", "Ca nghi ngờ", "Loại trừ"], bottom: 0 },
      grid: { left: 40, right: 20, top: 24, bottom: 48 },
      xAxis: { type: "category", data: dates },
      yAxis: { type: "value", minInterval: 1 },
      series: [
        { name: "Ca xác định", type: "bar", stack: "total", itemStyle: { color: "#dc2626" }, data: summary.epi_curve.map((d: any) => d.confirmed) },
        { name: "Ca có thể", type: "bar", stack: "total", itemStyle: { color: "#ea580c" }, data: summary.epi_curve.map((d: any) => d.probable) },
        { name: "Ca nghi ngờ", type: "bar", stack: "total", itemStyle: { color: "#d97706" }, data: summary.epi_curve.map((d: any) => d.suspected) },
        { name: "Loại trừ", type: "bar", stack: "total", itemStyle: { color: "#94a3b8" }, data: summary.epi_curve.map((d: any) => d.discarded) },
      ],
    });
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
  }, [summary]);

  useEffect(() => {
    if (!summary || !areaChartRef.current) return;
    const chart = echarts.init(areaChartRef.current);
    chart.setOption({
      tooltip: { trigger: "item" },
      series: [
        {
          name: "Địa bàn",
          type: "pie",
          radius: ["42%", "70%"],
          data: summary.by_area.map((a: any) => ({ name: a.area, value: a.count })),
          label: { fontSize: 11 },
        },
      ],
    });
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
  }, [summary]);

  const handleExport = async (scope: "summary" | "linelist") => {
    try {
      const csvText = await api.exportReport(scope, selectedOutbreakId || undefined);
      const blob = new Blob(["\uFEFF" + csvText], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `epitrace_${scope}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      setError(e?.message || "Từ chối xuất báo cáo.");
    }
  };

  if (!summary) {
    return <div className="p-6 text-sm text-slate-600">{error || "Đang tải bảng điều khiển dịch tễ..."}</div>;
  }

  const t = summary.totals;

  return (
    <div className="space-y-5 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Bảng điều khiển Giám sát Dịch tễ</h1>
          <p className="text-xs text-slate-500">{summary.privacy_notice}</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => handleExport("summary")}>
            <Download className="h-3.5 w-3.5" /> Xuất tổng hợp (CSV)
          </Button>
          {hasPermission("export:linelist") && (
            <Button variant="secondary" size="sm" onClick={() => handleExport("linelist")}>
              <Download className="h-3.5 w-3.5" /> Xuất danh sách ca phi định danh
            </Button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Tổng đợt ca bệnh</span>
            <Activity className="h-4 w-4 text-teal-700" />
          </div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{t.cases}</div>
          <div className="mt-1 text-[11px] text-slate-600">
            Xác định: {t.confirmed} · Có thể: {t.probable} · Nghi ngờ: {t.suspected}
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Theo dõi người tiếp xúc</span>
            <Users className="h-4 w-4 text-teal-700" />
          </div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{t.contacts_total}</div>
          <div className="mt-1 text-[11px] text-slate-600">
            Đang theo dõi: {t.contacts_active} · Chuyển ca: {t.contacts_converted}
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Leo thang triệu chứng</span>
            <ShieldAlert className="h-4 w-4 text-orange-600" />
          </div>
          <div className="mt-1 text-2xl font-bold text-orange-700">{t.escalated_contacts}</div>
          <div className="mt-1 text-[11px] text-slate-600">Cần đánh giá ca nghi ngờ ngay</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Phơi nhiễm chờ thẩm định</span>
            <AlertCircle className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-1 text-2xl font-bold text-amber-700">{t.pending_exposure_reviews}</div>
          <div className="mt-1 text-[11px] text-slate-600">Yêu cầu điều tra viên duyệt</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Nhật ký theo dõi ngày</span>
            <CheckCircle2 className="h-4 w-4 text-teal-700" />
          </div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{t.daily_monitoring_logs}</div>
          <div className="mt-1 text-[11px] text-slate-600">Cảnh báo mở: {t.open_alerts} · Việc mở: {t.open_tasks}</div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-4 lg:col-span-2">
          <h2 className="text-sm font-bold text-slate-900">Đường cong dịch (Theo ngày khởi phát · Asia/Ho_Chi_Minh)</h2>
          <div ref={epiChartRef} className="mt-2 h-64 w-full" />
        </Card>
        <Card className="p-4">
          <h2 className="text-sm font-bold text-slate-900">Phân bố theo địa bàn hành chính</h2>
          <div ref={areaChartRef} className="mt-2 h-64 w-full" />
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Cảnh báo dịch tễ</h2>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {alerts.length === 0 && <div className="text-xs text-slate-500">Không có cảnh báo.</div>}
            {alerts.map((a) => (
              <div key={a.id} className="flex items-start justify-between gap-2 rounded border border-slate-200 p-2.5 text-xs">
                <div>
                  <div className="flex items-center gap-1.5">
                    <Badge className={a.severity === "critical" ? "bg-red-100 text-red-800 border-red-300" : "bg-amber-100 text-amber-800 border-amber-300"}>
                      {a.severity === "critical" ? "Khẩn" : "Cảnh báo"}
                    </Badge>
                    <span className="font-semibold text-slate-900">{a.title}</span>
                  </div>
                  <p className="mt-1 text-slate-600">{a.message}</p>
                  <div className="mt-1 text-[11px] text-slate-400">{formatVnDateTime(a.created_at)}</div>
                </div>
                {!a.is_acknowledged && hasPermission("case:write") && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await api.acknowledgeAlert(a.id);
                      loadData();
                    }}
                  >
                    Đã tiếp nhận
                  </Button>
                )}
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-4">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Nhiệm vụ điều tra cần xử lý</h2>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {tasks.length === 0 && <div className="text-xs text-slate-500">Không có nhiệm vụ.</div>}
            {tasks.map((tk) => (
              <div key={tk.id} className="flex items-start justify-between gap-2 rounded border border-slate-200 p-2.5 text-xs">
                <div>
                  <div className="flex items-center gap-1.5">
                    <Badge className={tk.status === "done" ? "bg-emerald-100 text-emerald-800 border-emerald-300" : "bg-slate-100 text-slate-800 border-slate-300"}>
                      {tk.status === "done" ? "Hoàn tất" : "Đang mở"}
                    </Badge>
                    <span className="font-semibold text-slate-900">{tk.title}</span>
                  </div>
                  <p className="mt-1 text-slate-600">{tk.description}</p>
                  <div className="mt-1 text-[11px] text-slate-400">Hạn: {formatVnDateTime(tk.due_at)}</div>
                </div>
                {tk.status !== "done" && hasPermission("case:write") && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await api.updateTask(tk.id, "done");
                      loadData();
                    }}
                  >
                    Hoàn tất
                  </Button>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
