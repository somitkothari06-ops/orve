import { BrowserRouter, Routes, Route } from "react-router-dom";
import { lazy, Suspense } from "react";
import TerminalView from "./TerminalView";

const Landing = lazy(() => import("./landing/pages/Landing"));
const SignIn = lazy(() => import("./landing/pages/SignIn"));

function AppShell() {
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