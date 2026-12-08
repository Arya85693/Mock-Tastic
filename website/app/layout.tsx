import type { Metadata } from "next";
import "./globals.css";
import { StoreProvider } from "@/lib/store";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";
import { PourIntro } from "@/components/PourIntro";

export const metadata: Metadata = {
  title: "Mock-Tastic",
  description: "Discover, create, and review cocktail and mocktail recipes by what you have and what they cost.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@600;700&family=Libre+Franklin:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        <PourIntro />
        <StoreProvider>
          <Nav />
          <main>{children}</main>
          <Footer />
        </StoreProvider>
      </body>
    </html>
  );
}
