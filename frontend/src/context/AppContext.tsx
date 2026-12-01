import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "@/lib/api";

export interface AppUser {
  id: string;
  username: string;
  full_name: string;
  email: string;
  role_code: string;
  role_name: string;
  organization_id: string;
  organization_name: string;
  permissions: string[];
  demo_mode: boolean;
}

interface AppContextValue {
  user: AppUser | null;
  loadingAuth: boolean;
  demoMode: boolean;
  diseases: any[];
  outbreaks: any[];
  areas: any[];
  selectedOutbreakId: string;
  setSelectedOutbreakId: (id: string) => void;
  selectedAreaId: string;
  setSelectedAreaId: (id: string) => void;
  selectedPersonId: string | null;
  selectedCaseId: string | null;
  selectEntity: (personId: string | null, caseId?: string | null) => void;
  loginWithCredentials: (username: string, password: string) => Promise<void>;
  logout: () => void;
  hasPermission: (perm: string) => boolean;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AppUser | null>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [diseases, setDiseases] = useState<any[]>([]);
  const [outbreaks, setOutbreaks] = useState<any[]>([]);
  const [areas, setAreas] = useState<any[]>([]);
  const [selectedOutbreakId, setSelectedOutbreakId] = useState<string>("");
  const [selectedAreaId, setSelectedAreaId] = useState<string>("");
  const [selectedPersonId, setSelectedPersonId] = useState<string | null>(null);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);

  const loadBootstrapMetadata = useCallback(async () => {
    try {
      const [ds, obs, ars] = await Promise.all([
        api.getDiseases(),
        api.getOutbreaks(),
        api.getAdministrativeAreas(),
      ]);
      setDiseases(ds);
      setOutbreaks(obs);
      setAreas(ars);
      if (obs.length > 0) {
        setSelectedOutbreakId((prev) => prev || obs[0].id);
      }
    } catch {
      // handled gracefully when viewer lacks some metadata
    }
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setLoadingAuth(false);
      return;
    }
    api
      .getMe()
      .then((u) => {
        setUser(u);
        return loadBootstrapMetadata();
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      })
      .finally(() => setLoadingAuth(false));
  }, [loadBootstrapMetadata]);

  const loginWithCredentials = async (username: string, password: string) => {
    const res = await api.login(username, password);
    setStoredToken(res.access_token);
    setUser(res.user);
    await loadBootstrapMetadata();
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
    setSelectedPersonId(null);
    setSelectedCaseId(null);
  };

  const selectEntity = (personId: string | null, caseId: string | null = null) => {
    setSelectedPersonId(personId);
    setSelectedCaseId(caseId);
  };

  const hasPermission = (perm: string) => {
    if (!user) return false;
    return user.role_code === "system_admin" || user.permissions.includes(perm);
  };

  const envDemo = (import.meta.env.VITE_DEMO_MODE ?? "true") !== "false";
  const demoMode = user ? user.demo_mode : envDemo;

  return (
    <AppContext.Provider
      value={{
        user,
        loadingAuth,
        demoMode,
        diseases,
        outbreaks,
        areas,
        selectedOutbreakId,
        setSelectedOutbreakId,
        selectedAreaId,
        setSelectedAreaId,
        selectedPersonId,
        selectedCaseId,
        selectEntity,
        loginWithCredentials,
        logout,
        hasPermission,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
