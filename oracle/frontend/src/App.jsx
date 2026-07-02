import { BrowserRouter, Routes, Route, useNavigate } from "react-router-dom";
import { lazy, Suspense, useEffect } from "react";
import TerminalView from "./TerminalView";
import { supabase } from "./lib/supabase";

const Landing = lazy(() => import("./landing/pages/Landing"));
const SignIn = lazy(() => import("./landing/pages/SignIn"));

const BACKEND = "https://orve-backend.onrender.com";

function AppShell() {
  const navigate = useNavigate();

  useEffect(() => {
    // Keep Render backend warm — ping every 4 minutes so it never cold-starts
    fetch(`${BACKEND}/health`).catch(() => {});
    const id = setInterval(() => fetch(`${BACKEND}/health`).catch(() => {}), 4 * 60 * 1000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    // Handle OAuth callback — Supabase puts tokens in the URL hash on return
    supabase.auth.getSession().then(({ data: { session } }) => {
      const path = window.location.pathname;
      if (session && (path === '/' || path === '/signin')) {
        navigate('/app', { replace: true });
      }
    });

    const { data: { subscription } } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === 'SIGNED_IN' && session) {
        const path = window.location.pathname;
        if (path !== '/app') navigate('/app', { replace: true });
      }
    });

    return () => subscription.unsubscribe();
  }, [navigate]);

  return (
    <Routes>
      <Route path="/" element={
        <Suspense fallback={null}>
          <Landing />
        </Suspense>
      } />
      <Route path="/signin" element={
        <Suspense fallback={null}>
          <SignIn />
        </Suspense>
      } />
      <Route path="/app" element={<TerminalView />} />
      <Route path="*" element={<TerminalView />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  );
}