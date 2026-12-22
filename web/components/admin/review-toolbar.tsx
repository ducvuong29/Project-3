"use client";

import { Search } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  SORT_VALUES,
  STATUS_VALUES,
  hasNarrowing,
  type ReviewFilters,
  type SortKey,
  type StatusFilter,
} from "@/lib/admin/review";
import type { CrawlCandidateFacets, FacetValue } from "@/lib/api-types";
import { ADMIN_REVIEW } from "@/lib/strings";

const SELECT_CLASS =
  "h-field min-h-touch-target w-full min-w-0 rounded-control border border-border-strong bg-surface px-3 text-body outline-none hover:border-foreground focus-visible:border-primary";

type Option = { value: string; label: string };

function Field({
  id,
  label,
  children,
}: {
  id: string;
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-label font-semibold">
        {label}
      </label>
      {children}
    </div>
  );
}

function Select({
  id,
  label,
  value,
  options,
  onChange,
  allLabel = ADMIN_REVIEW.filterAll,
}: {
  id: string;
  label: string;
  value: string;
  options: Option[];
  onChange: (value: string) => void;
  allLabel?: string | null;
}) {
  // A value that is in the URL but not in the facets yet stays selectable.
  const known = options.some((option) => option.value === value);
  return (
    <Field id={id} label={label}>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={SELECT_CLASS}
      >
        {allLabel !== null ? <option value="">{allLabel}</option> : null}
        {value && !known ? <option value={value}>{value}</option> : null}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Field>
  );
}

function facetOptions(
  facet: FacetValue[] | undefined,
  label: (value: string) => string = (value) => value,
): Option[] {
  return (facet ?? [])
    .filter((entry): entry is FacetValue & { value: string } => Boolean(entry.value))
    .map((entry) => ({
      value: entry.value,
      label: ADMIN_REVIEW.facetOption(label(entry.value), entry.count),
    }));
}

export function ReviewToolbar({
  filters,
  query,
  onQueryChange,
  onChange,
  facets,
  domainLabels,
}: {
  filters: ReviewFilters;
  query: string;
  onQueryChange: (value: string) => void;
  onChange: (patch: Partial<ReviewFilters>) => void;
  facets: CrawlCandidateFacets | null;
  domainLabels: Map<string, string>;
}) {
  const statuses: Option[] = STATUS_VALUES.map((value) => ({
    value,
    label: ADMIN_REVIEW.status[value],
  }));
  const sorts: Option[] = SORT_VALUES.map((value) => ({
    value,
    label: ADMIN_REVIEW.sort[value],
  }));
  return (
    <div
      role="search"
      aria-label={ADMIN_REVIEW.filtersLabel}
      className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
    >
      <div className="flex min-w-0 flex-col gap-1 sm:col-span-2">
        <label htmlFor="admin-review-search" className="text-label font-semibold">
          {ADMIN_REVIEW.searchLabel}
        </label>
        <div className="relative">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            id="admin-review-search"
            type="search"
            placeholder={ADMIN_REVIEW.searchPlaceholder}
            value={query}
            onChange={(event) => onQueryChange(event.target.value)}
            className="w-full pl-9"
          />
        </div>
      </div>
      <Select
        id="admin-review-status"
        label={ADMIN_REVIEW.filterStatus}
        value={filters.status}
        options={statuses}
        allLabel={null}
        onChange={(value) => onChange({ status: value as StatusFilter })}
      />
      <Select
        id="admin-review-sort"
        label={ADMIN_REVIEW.sortLabel}
        value={filters.sort}
        options={sorts}
        allLabel={null}
        onChange={(value) => onChange({ sort: value as SortKey, page: 1 })}
      />
      <Select
        id="admin-review-domain"
        label={ADMIN_REVIEW.filterDomain}
        value={filters.domain}
        options={facetOptions(
          facets?.suggested_domain,
          (value) => domainLabels.get(value) ?? value,
        )}
        onChange={(value) => onChange({ domain: value })}
      />
      <Select
        id="admin-review-doctype"
        label={ADMIN_REVIEW.filterDocType}
        value={filters.docType}
        options={facetOptions(facets?.doc_type_name)}
        onChange={(value) => onChange({ docType: value })}
      />
      <Select
        id="admin-review-agency"
        label={ADMIN_REVIEW.filterAgency}
        value={filters.agency}
        options={facetOptions(facets?.agency_name)}
        onChange={(value) => onChange({ agency: value })}
      />
      <Field id="admin-review-from" label={ADMIN_REVIEW.issuedFrom}>
        <Input
          id="admin-review-from"
          type="date"
          value={filters.issuedFrom}
          max={filters.issuedTo || undefined}
          onChange={(event) => onChange({ issuedFrom: event.target.value })}
        />
      </Field>
      <Field id="admin-review-to" label={ADMIN_REVIEW.issuedTo}>
        <Input
          id="admin-review-to"
          type="date"
          value={filters.issuedTo}
          min={filters.issuedFrom || undefined}
          onChange={(event) => onChange({ issuedTo: event.target.value })}
        />
      </Field>
      <div className="flex min-h-touch-target items-center gap-3 sm:col-span-2 lg:col-span-4">
        <label className="flex min-h-touch-target items-center gap-2 text-body-sm">
          <input
            type="checkbox"
            checked={filters.inCorpus}
            onChange={(event) => onChange({ inCorpus: event.target.checked })}
            className="size-4 accent-primary"
          />
          {ADMIN_REVIEW.alreadyInCorpus}
        </label>
        {hasNarrowing(filters) ? (
          <Button
            type="button"
            variant="ghost"
            className="min-h-touch-target"
            onClick={() => onChange({ ...clearedFilters(filters) })}
          >
            {ADMIN_REVIEW.clearFilters}
          </Button>
        ) : null}
      </div>
    </div>
  );
}

function clearedFilters(filters: ReviewFilters): ReviewFilters {
  return {
    ...filters,
    q: "",
    status: "pending",
    domain: "",
    docType: "",
    agency: "",
    issuedFrom: "",
    issuedTo: "",
    inCorpus: false,
    page: 1,
  };
}
