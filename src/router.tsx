import { createBrowserRouter, type RouteObject } from "react-router";

import { Dashboard } from "@/routes/app";
import { LandingPage } from "@/routes/index";
import { NotFound, Root, RootError } from "@/routes/root";
import { SignIn } from "@/routes/sign-in";
import { SignUp } from "@/routes/sign-up";

export const routes: RouteObject[] = [
  {
    element: <Root />,
    errorElement: <RootError />,
    children: [
      { path: "/", element: <LandingPage /> },
      { path: "/app", element: <Dashboard /> },
      { path: "/sign-in", element: <SignIn /> },
      { path: "/sign-up", element: <SignUp /> },
      { path: "*", element: <NotFound /> },
    ],
  },
];

export const createAppRouter = () => createBrowserRouter(routes);
