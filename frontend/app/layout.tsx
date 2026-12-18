import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "FactCheck Agent",
  description: "Vérification de posts en arabe, en darija et en français",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr">
      <body className="bg-white text-neutral-900 antialiased">{children}</body>
    </html>
  );
}
