import { useState } from "react";
import { Activity, BarChart3, BookOpen, ClipboardList, GitFork, LogOut, Map, Radar } from "lucide-react";
import { AppProvider, useApp } from "@/context/AppContext";
import { DemoBanner } from "@/components/DemoBanner";
import { GuideModal, GuideTabTarget } from "@/components/GuideModal";
import { LoginPage } from "@/pages/LoginPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { GisWorkspacePage } from "@/pages/GisWorkspacePage";
import { GraphPage } from "@/pages/GraphPage";
import { CasesFollowupPage } from "@/pages/CasesFollowupPage";
import { AnalysisRulesAuditPage } from "@/pages/AnalysisRulesAuditPage";
import { Badge, Button } from "@/components/ui/Primitives";

type NavId = GuideTabTarget;

function MainShell() {
  const { user, loadingAuth, logout, hasPermission } = useApp();
  const [nav, setNav] = useState<NavId>("gis");
  const [guideOpen, setGuideOpen] = useState(false);

  if (loadingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-600">
        Đang khởi tạo phiên làm việc EpiTrace GIS...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  const effectiveNav: NavId = nav === "gis" && !hasPermission("gis:read") ? "dashboard" : nav;

  const navItems: Array<{ id: NavId; label: string; icon: any; show: boolean }> = [
    { id: "gis", label: "Không gian GIS", icon: Map, show: hasPermission("gis:read") },
    { id: "graph", label: "Đồ thị F0..Fn", icon: GitFork, show: hasPermission("case:read") },
    { id: "cases", label: "Ca bệnh & Theo dõi", icon: ClipboardList, show: hasPermission("case:read") || hasPermission("followup:read") },
    { id: "analysis", label: "Phân tích & Quy tắc", icon: Radar, show: true },
    { id: "dashboard", label: "Bảng điều khiển", icon: BarChart3, show: hasPermission("dashboard:read") },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 overflow-x-hidden">
      <DemoBanner />
      <header className="border-b border-slate-200 bg-white px-3 sm:px-4 py-2 flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2 sm:gap-4 w-full lg:w-auto">
          <div className="flex items-center justify-between w-full sm:w-auto">
            <div className="flex items-center gap-2 font-bold text-teal-800">
              <Activity className="h-5 w-5" />
              <span>EpiTrace GIS</span>
            </div>
            <div className="flex items-center gap-1.5 sm:hidden">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setGuideOpen(true)}
                className="border-teal-300 bg-teal-50 text-teal-900"
              >
                <BookOpen className="h-3.5 w-3.5" /> Hướng dẫn
              </Button>
              <Button size="sm" variant="outline" onClick={logout}>
                <LogOut className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
          <nav className="flex items-center gap-1 overflow-x-auto w-full sm:w-auto pb-1 sm:pb-0">
            {navItems
              .filter((n) => n.show)
              .map((n) => {
                const Icon = n.icon;
                const active = effectiveNav === n.id;
                return (
                  <button
                    key={n.id}
                    onClick={() => setNav(n.id)}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                      active
                        ? "bg-teal-700 text-white"
                        : "text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {n.label}
                  </button>
                );
              })}
          </nav>
        </div>

        <div className="hidden sm:flex items-center gap-2.5 text-xs">
          <Button
            size="sm"
            variant="outline"
            onClick={() => setGuideOpen(true)}
            className="border-teal-300 bg-teal-50 text-teal-900 hover:bg-teal-100"
          >
            <BookOpen className="h-3.5 w-3.5" /> Hướng dẫn
          </Button>
          <div className="text-right hidden sm:block">
            <div className="font-semibold text-slate-900">{user.full_name}</div>
            <div className="text-[11px] text-slate-500">{user.organization_name}</div>
          </div>
          <Badge className="bg-slate-100 text-slate-800 border-slate-300">{user.role_name}</Badge>
          <Button size="sm" variant="outline" onClick={logout}>
            <LogOut className="h-3.5 w-3.5" /> Đăng xuất
          </Button>
        </div>
      </header>

      <div className="flex-1">
        {effectiveNav === "gis" && <GisWorkspacePage />}
        {effectiveNav === "graph" && <GraphPage />}
        {effectiveNav === "cases" && <CasesFollowupPage />}
        {effectiveNav === "analysis" && <AnalysisRulesAuditPage />}
        {effectiveNav === "dashboard" && <DashboardPage />}
      </div>

      <GuideModal
        open={guideOpen}
        onClose={() => setGuideOpen(false)}
        onNavigate={(tab) => setNav(tab)}
        isAuthenticated={true}
      />
    </div>
  );
}

export default function App() {
  return (
    <AppProvider>
      <MainShell />
    </AppProvider>
  );
}
