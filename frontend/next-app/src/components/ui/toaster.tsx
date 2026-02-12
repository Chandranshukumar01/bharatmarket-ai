"use client"

import { useToast } from "../../hooks/use-toast"
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "./card"
import { X } from "lucide-react"

export function Toaster() {
  const { toasts, dismiss } = useToast()

  return (
    <div className="fixed top-0 z-[100] flex max-h-screen w-full flex-col-reverse p-4 sm:bottom-0 sm:right-0 sm:top-auto sm:flex-col md:max-w-[420px]">
      {toasts.map(function ({ id, title, description, variant, ...props }) {
        return (
          <Card
            key={id}
            className={`mb-4 shadow-lg animate-in slide-in-from-right-full duration-300 ${
              variant === "destructive"
                ? "border-destructive bg-destructive/10 text-destructive"
                : "bg-background"
            }`}
            {...props}
          >
            <div className="grid gap-1 p-4 pr-8 relative">
              {title && <CardTitle className="text-sm font-bold">{title}</CardTitle>}
              {description && (
                <CardDescription className={variant === "destructive" ? "text-destructive/90" : ""}>
                  {description}
                </CardDescription>
              )}
              <button
                onClick={() => dismiss(id)}
                className="absolute right-2 top-2 rounded-md p-1 opacity-50 transition-opacity hover:opacity-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </Card>
        )
      })}
    </div>
  )
}
