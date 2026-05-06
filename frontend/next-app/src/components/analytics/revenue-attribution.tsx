"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../../components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../../components/ui/select"
import { Sankey, Tooltip, ResponsiveContainer } from "recharts"
import axios from "axios"

interface AttributionProps {
  customerId?: string
}

interface SankeyNode {
    name: string;
}

interface SankeyLink {
    source: number;
    target: number;
    value: number;
}

interface SankeyData {
    nodes: SankeyNode[];
    links: SankeyLink[];
}

export function RevenueAttribution({ customerId = "demo_customer" }: AttributionProps) {
  const [data, setData] = useState<SankeyData | null>(null)
  const [model, setModel] = useState("linear")
  const [loading, setLoading] = useState(true)
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
        setIsMounted(true);
  }, []);

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true)
      try {
        const apiUrl = process.env.NEXT_PUBLIC_API_URL || ""
        const response = await axios.get<SankeyData>(`${apiUrl}/attribution/customer/${customerId}/sankey`)
        setData(response.data)
      } catch (error) {
        console.error("Error fetching attribution data:", error)
        // Demo fallback
        setData({
          nodes: [
            { name: "Campaign: Diwali" },
            { name: "Campaign: Dhanteras" },
            { name: "Purchases" },
            { name: "Product: Gold Ring" }
          ],
          links: [
            { source: 0, target: 1, value: 1 },
            { source: 1, target: 2, value: 1 },
            { source: 2, target: 3, value: 15000 }
          ]
        })
      } finally {
        setLoading(false)
      }
    };
    fetchData()
  }, [customerId, model])

  if (loading) return <div className="p-8 animate-pulse bg-muted rounded-lg h-[400px] flex items-center justify-center">Loading Attribution...</div>

  return (
    <Card className="w-full">
      <CardHeader>
        <div className="flex justify-between items-center">
          <div>
            <CardTitle>Revenue Attribution Journey</CardTitle>
            <CardDescription>Multi-touch journey from campaign to conversion</CardDescription>
          </div>
          <div className="flex gap-2">
            <Select value={model} onValueChange={setModel}>
              <SelectTrigger className="w-[180px]">
                <SelectValue placeholder="Attribution Model" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="linear">Linear</SelectItem>
                <SelectItem value="time_decay">Time Decay</SelectItem>
                <SelectItem value="position">Position Based</SelectItem>
                <SelectItem value="data_driven">Data Driven</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="h-[400px] w-full min-h-[400px]">
          {data && data.nodes && data.nodes.length > 0 ? (
            <>
              {isMounted ? (
                <ResponsiveContainer width="100%" height="100%">
                  <Sankey
                    data={data}
                    node={{ stroke: "#777", strokeWidth: 2 }}
                    link={{ stroke: "#ddd" }}
                    margin={{ top: 20, left: 20, right: 20, bottom: 20 }}
                  >
                    <Tooltip />
                  </Sankey>
                </ResponsiveContainer>
              ) : (
                <div className="h-full w-full bg-muted/20 animate-pulse rounded" />
              )}
            </>
          ) : (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              No journey data found for this customer.
            </div>
          )}
        </div>

        <div className="mt-6">
          <h4 className="text-sm font-semibold mb-3">Model Insight</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
             <div className="p-3 border rounded-lg bg-slate-50">
                <p className="text-xs text-slate-500 uppercase font-bold mb-1">Current Model</p>
                <p className="text-sm font-medium">{model.replace('_', ' ').toUpperCase()}</p>
             </div>
             <div className="p-3 border rounded-lg bg-green-50">
                <p className="text-xs text-green-600 uppercase font-bold mb-1">Attributed Revenue</p>
                <p className="text-sm font-medium text-green-700">₹42,500.00</p>
             </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
