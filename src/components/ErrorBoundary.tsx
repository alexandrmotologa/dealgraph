"use client";

import React from "react";

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  State
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      message: error?.message || "An unexpected interface error occurred.",
    };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="dg-card mx-auto my-10 max-w-xl border-[#fecdd3] bg-[#fff1f2] p-6"
        >
          <h2 className="font-serif text-xl font-semibold text-[#9f1239]">
            Unable to render this view
          </h2>
          <p className="mt-2 text-sm text-[#475569]">{this.state.message}</p>
          <button
            type="button"
            className="dg-btn-secondary mt-4"
            onClick={() => this.setState({ hasError: false, message: "" })}
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
