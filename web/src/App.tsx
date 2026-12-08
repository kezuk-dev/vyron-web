import { Route, Routes } from "react-router-dom";
import { RequireAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Home } from "./pages/Home";
import { AuthPage } from "./pages/AuthPage";
import { Downloads } from "./pages/Downloads";
import { Panel } from "./pages/Panel";
import { ServerPage } from "./pages/ServerPage";
import { NotFound } from "./pages/NotFound";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="connexion" element={<AuthPage mode="login" />} />
        <Route path="inscription" element={<AuthPage mode="register" />} />
        <Route path="telechargements" element={<RequireAuth><Downloads /></RequireAuth>} />
        <Route path="panel" element={<RequireAuth><Panel /></RequireAuth>} />
        <Route path="panel/:id" element={<RequireAuth><ServerPage /></RequireAuth>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
