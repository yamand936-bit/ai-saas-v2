"use client";

import { useState, useEffect } from "react";
import Sidebar from "@/components/Sidebar";
import api from "@/lib/api";

interface Product {
  id: string;
  name: string;
  sku: string;
  price: number;
  description: string;
}

const EMPTY_FORM = { name: "", sku: "", price: "", description: "" };

export default function ProductsPage({ params: { locale } }: { params: { locale: string } }) {
  const [products, setProducts]   = useState<Product[]>([]);
  const [loading, setLoading]     = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm]           = useState(EMPTY_FORM);
  const [saving, setSaving]       = useState(false);
  const [toast, setToast]         = useState<{ type: "success" | "error"; msg: string } | null>(null);

  const showToast = (type: "success" | "error", msg: string) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 3000);
  };

  const fetchProducts = async () => {
    setLoading(true);
    try {
      const res = await api.get("/products");
      setProducts(res.data.products ?? []);
    } catch {
      showToast("error", "Failed to load products.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, []);

  const handleAdd = async () => {
    if (!form.name || !form.sku || !form.price) {
      showToast("error", "Name, SKU, and price are required.");
      return;
    }
    setSaving(true);
    try {
      await api.post("/products", {
        name:        form.name,
        sku:         form.sku,
        price:       parseFloat(form.price),
        description: form.description,
      });
      setForm(EMPTY_FORM);
      setShowModal(false);
      showToast("success", "Product added successfully.");
      await fetchProducts();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      showToast("error", typeof detail === "string" ? detail : "Failed to add product.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.delete(`/products/${id}`);
      showToast("success", "Product deleted.");
      setProducts((prev) => prev.filter((p) => p.id !== id));
    } catch {
      showToast("error", "Failed to delete product.");
    }
  };

  return (
    <div className="flex bg-slate-900 min-h-screen">
      <Sidebar locale={locale} />
      <main className="flex-1 p-8">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-3xl font-bold">Products &amp; Services</h1>
          <button
            onClick={() => setShowModal(true)}
            className="px-4 py-2 bg-blue-600 rounded hover:bg-blue-500 font-semibold"
          >
            + Add Product
          </button>
        </div>

        {/* Toast */}
        {toast && (
          <div
            className={`mb-4 p-3 rounded text-sm ${
              toast.type === "success"
                ? "bg-green-900/40 text-green-400"
                : "bg-red-900/40 text-red-400"
            }`}
          >
            {toast.msg}
          </div>
        )}

        {/* Product list */}
        {loading ? (
          <div className="text-blue-400">Loading products…</div>
        ) : products.length === 0 ? (
          <div className="text-slate-400 text-center mt-20">
            No products yet. Click "+ Add Product" to create one.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {products.map((p) => (
              <div
                key={p.id}
                className="bg-slate-800 p-6 rounded-xl border border-slate-700 flex justify-between items-start"
              >
                <div>
                  <h3 className="text-lg font-bold">{p.name}</h3>
                  <p className="text-slate-400 mt-1 text-sm">SKU: {p.sku}</p>
                  {p.description && (
                    <p className="text-slate-500 text-sm mt-1 line-clamp-2">{p.description}</p>
                  )}
                  <p className="mt-4 font-semibold text-lg">${p.price.toFixed(2)}</p>
                </div>
                <div className="flex flex-col gap-2 ml-2">
                  <button
                    onClick={() => handleDelete(p.id)}
                    className="text-red-400 hover:text-red-300 text-sm"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Add Product Modal */}
        {showModal && (
          <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
            <div className="bg-slate-800 p-8 rounded-xl border border-slate-700 w-full max-w-md shadow-2xl">
              <h2 className="text-xl font-bold mb-6">Add New Product</h2>
              <div className="space-y-4">
                <input
                  type="text"
                  placeholder="Product Name *"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="w-full p-3 bg-slate-900 border border-slate-600 rounded outline-none focus:border-blue-500"
                />
                <input
                  type="text"
                  placeholder="SKU *"
                  value={form.sku}
                  onChange={(e) => setForm({ ...form, sku: e.target.value })}
                  className="w-full p-3 bg-slate-900 border border-slate-600 rounded outline-none focus:border-blue-500"
                />
                <input
                  type="number"
                  placeholder="Price *"
                  step="0.01"
                  min="0"
                  value={form.price}
                  onChange={(e) => setForm({ ...form, price: e.target.value })}
                  className="w-full p-3 bg-slate-900 border border-slate-600 rounded outline-none focus:border-blue-500"
                />
                <textarea
                  placeholder="Description (optional)"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="w-full p-3 bg-slate-900 border border-slate-600 rounded outline-none focus:border-blue-500 h-24"
                />
              </div>
              <div className="flex justify-end gap-3 mt-6 pt-4 border-t border-slate-700">
                <button
                  onClick={() => { setShowModal(false); setForm(EMPTY_FORM); }}
                  className="px-4 py-2 text-slate-300 hover:text-white"
                  disabled={saving}
                >
                  Cancel
                </button>
                <button
                  onClick={handleAdd}
                  disabled={saving}
                  className="px-6 py-2 bg-blue-600 hover:bg-blue-500 rounded font-semibold disabled:opacity-50"
                >
                  {saving ? "Adding…" : "Add Product"}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
