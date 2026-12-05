import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";
import { PwaRegistrar } from "@/components/PwaRegistrar";
import { StoreCartDrawer } from "@/components/StoreCartDrawer";
import { StoreCartProvider } from "@/lib/store-cart";

export const metadata: Metadata = {
  title: "VIN.AI — ИИ-снабженец автозапчастей по VIN/Frame, фото и голосу (MCP + ЮKassa)",
  description:
    "Интеллектуальная омниканальная платформа подбора и заказа автозапчастей для легковых авто, грузовиков/коммерции и мототехники. 4 корзины, MCP-агент и оплата ЮKassa.",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "VIN.AI",
  },
};

export const viewport: Viewport = {
  themeColor: "#0A1120",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru">
      <body className="vin-grid-bg min-h-screen bg-vin-bg text-vin-text pb-20 lg:pb-0 flex flex-col">
        <StoreCartProvider>
          <PwaRegistrar />
          <Navbar />
          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 sm:px-6">{children}</main>
          <Footer />
          <StoreCartDrawer />
        </StoreCartProvider>
      </body>
    </html>
  );
}
