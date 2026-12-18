"use client";

import { Search } from "lucide-react";
import type { Ref } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  hasActiveFilters,
  NO_FILTERS,
  type DocumentFilters,
  type ProcessingFilter,
} from "@/lib/admin/documents";
import type { DomainOption, EffectiveStatus } from "@/lib/api-types";
import { ADMIN_DOCUMENTS } from "@/lib/strings";

const SELECT_CLASS =
  "h-field w-full min-w-0 rounded-control border border-border-strong bg-surface px-3 text-body outline-none hover:border-foreground focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-ring/40";

function FilterSelect({
  id,
  label,
  value,
  onChange,
  options,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-label font-semibold">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={SELECT_CLASS}
      >
        <option value="all">{ADMIN_DOCUMENTS.filterAll}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

// Carbon-style table toolbar: labelled search plus filters for the fields the
// document list actually carries (legal effect, processing state, domain).
export function DocumentsToolbar({
  query,
  onQueryChange,
  searchRef,
  filters,
  onFiltersChange,
  domains,
}: {
  query: string;
  onQueryChange: (value: string) => void;
  searchRef: Ref<HTMLInputElement>;
  filters: DocumentFilters;
  onFiltersChange: (next: DocumentFilters) => void;
  domains: DomainOption[];
}) {
  const effective: { value: EffectiveStatus; label: string }[] = [
    { value: "in_force", label: ADMIN_DOCUMENTS.effective.inForce },
    { value: "replaced_repealed", label: ADMIN_DOCUMENTS.effective.expired },
    { value: "not_yet_in_force", label: ADMIN_DOCUMENTS.effective.notYet },
  ];
  const processing: { value: ProcessingFilter; label: string }[] = [
    { value: "ready", label: ADMIN_DOCUMENTS.processingFilter.ready },
    { value: "processing", label: ADMIN_DOCUMENTS.processingFilter.processing },
    { value: "failed", label: ADMIN_DOCUMENTS.processingFilter.failed },
  ];
  return (
    <div
      role="group"
      aria-label={ADMIN_DOCUMENTS.filtersLabel}
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,2fr)_repeat(3,minmax(0,1fr))_auto] lg:items-end"
    >
      <div className="flex min-w-0 flex-col gap-1 sm:col-span-2 lg:col-span-1">
        <label htmlFor="admin-documents-search" className="text-label font-semibold">
          {ADMIN_DOCUMENTS.searchLabel}
        </label>
        <div className="relative">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            ref={searchRef}
            id="admin-documents-search"
            type="search"
            placeholder={ADMIN_DOCUMENTS.search}
            value={query}
            onChange={(event) => onQueryChange(event.target.value)}
            className="w-full pl-9"
          />
        </div>
      </div>
      <FilterSelect
        id="admin-filter-effective"
        label={ADMIN_DOCUMENTS.filterEffective}
        value={filters.effective}
        options={effective}
        onChange={(value) =>
          onFiltersChange({ ...filters, effective: value as DocumentFilters["effective"] })
        }
      />
      <FilterSelect
        id="admin-filter-processing"
        label={ADMIN_DOCUMENTS.filterProcessing}
        value={filters.processing}
        options={processing}
        onChange={(value) =>
          onFiltersChange({ ...filters, processing: value as ProcessingFilter })
        }
      />
      <FilterSelect
        id="admin-filter-domain"
        label={ADMIN_DOCUMENTS.filterDomain}
        value={filters.domain}
        options={domains}
        onChange={(value) => onFiltersChange({ ...filters, domain: value })}
      />
      {hasActiveFilters(filters) ? (
        <Button
          type="button"
          variant="ghost"
          className="min-h-touch-target justify-self-start"
          onClick={() => onFiltersChange(NO_FILTERS)}
        >
          {ADMIN_DOCUMENTS.clearFilters}
        </Button>
      ) : null}
    </div>
  );
}
