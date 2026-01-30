"""Download Shopify GraphQL schema using introspection."""
import json
import sys

import httpx
from dotenv import load_dotenv
import os

load_dotenv()

SHOPIFY_SHOP_URL = os.getenv("SHOPIFY_SHOP_URL")
SHOPIFY_API_TOKEN = os.getenv("SHOPIFY_API_TOKEN")
SHOPIFY_API_VERSION = os.getenv("SHOPIFY_API_VERSION", "2024-01")

GRAPHQL_URL = f"https://{SHOPIFY_SHOP_URL}/admin/api/{SHOPIFY_API_VERSION}/graphql.json"

INTROSPECTION_QUERY = """
query IntrospectionQuery {
  __schema {
    queryType { name }
    mutationType { name }
    subscriptionType { name }
    types {
      ...FullType
    }
    directives {
      name
      description
      locations
      args {
        ...InputValue
      }
    }
  }
}

fragment FullType on __Type {
  kind
  name
  description
  fields(includeDeprecated: true) {
    name
    description
    args {
      ...InputValue
    }
    type {
      ...TypeRef
    }
    isDeprecated
    deprecationReason
  }
  inputFields {
    ...InputValue
  }
  interfaces {
    ...TypeRef
  }
  enumValues(includeDeprecated: true) {
    name
    description
    isDeprecated
    deprecationReason
  }
  possibleTypes {
    ...TypeRef
  }
}

fragment InputValue on __InputValue {
  name
  description
  type { ...TypeRef }
  defaultValue
}

fragment TypeRef on __Type {
  kind
  name
  ofType {
    kind
    name
    ofType {
      kind
      name
      ofType {
        kind
        name
        ofType {
          kind
          name
          ofType {
            kind
            name
            ofType {
              kind
              name
              ofType {
                kind
                name
              }
            }
          }
        }
      }
    }
  }
}
"""


def introspection_to_sdl(introspection_result):
    """Convert introspection result to SDL (simplified version)."""
    schema = introspection_result["data"]["__schema"]
    sdl_parts = []

    # Add query type
    if schema.get("queryType"):
        sdl_parts.append(f"type {schema['queryType']['name']} {{")
        sdl_parts.append("  # Query fields will be introspected")
        sdl_parts.append("}")

    # Add basic scalar types
    sdl_parts.extend([
        "scalar Boolean",
        "scalar DateTime",
        "scalar Decimal",
        "scalar Float",
        "scalar HTML",
        "scalar ID",
        "scalar Int",
        "scalar JSON",
        "scalar Money",
        "scalar String",
        "scalar URL",
        "scalar UnsignedInt64",
    ])

    return "\n".join(sdl_parts)


def main():
    """Download and save Shopify GraphQL schema."""
    headers = {
        "Content-Type": "application/json",
        "X-Shopify-Access-Token": SHOPIFY_API_TOKEN,
    }

    print(f"Downloading schema from {GRAPHQL_URL}...")

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                GRAPHQL_URL,
                json={"query": INTROSPECTION_QUERY},
                headers=headers,
            )
            response.raise_for_status()
            result = response.json()

            if "errors" in result:
                print(f"GraphQL errors: {result['errors']}")
                sys.exit(1)

            # Save the full introspection result as JSON
            with open("graphql/schema.json", "w") as f:
                json.dump(result, f, indent=2)
            print("Saved introspection result to graphql/schema.json")

            # For ariadne-codegen, we need SDL format
            # Since Shopify doesn't provide direct SDL access via API,
            # we'll use the graphql-core library to convert
            # For now, we'll create a minimal schema file
            print("\nNote: For full schema generation, use graphql-cli or download from Shopify GraphQL docs")
            print("Creating minimal schema placeholder...")

            minimal_schema = """
# Minimal Shopify GraphQL Schema
# For production use, download the full schema from Shopify's documentation
# or use the Shopify CLI: shopify graphql schema

scalar DateTime
scalar Money
scalar Decimal
scalar JSON
scalar URL
scalar HTML
scalar UnsignedInt64

type Query {
  orders(first: Int, after: String, query: String): OrderConnection!
}

type OrderConnection {
  edges: [OrderEdge!]!
  pageInfo: PageInfo!
}

type OrderEdge {
  cursor: String!
  node: Order!
}

type PageInfo {
  hasNextPage: Boolean!
  hasPreviousPage: Boolean!
  startCursor: String
  endCursor: String
}

type Order {
  id: ID!
  name: String!
  legacyResourceId: UnsignedInt64!
  createdAt: DateTime!
  updatedAt: DateTime!
  email: String
  tags: [String!]!
  displayFinancialStatus: OrderDisplayFinancialStatus
  displayFulfillmentStatus: OrderDisplayFulfillmentStatus
  totalPriceSet: MoneyBag!
  subtotalPriceSet: MoneyBag!
  totalShippingPriceSet: MoneyBag!
  totalTaxSet: MoneyBag!
  totalDiscountsSet: MoneyBag!
  shippingAddress: MailingAddress
  billingAddress: MailingAddress
  lineItems(first: Int, after: String): LineItemConnection!
  customAttributes: [Attribute!]!
}

type MoneyBag {
  shopMoney: MoneyV2!
  presentmentMoney: MoneyV2!
}

type MoneyV2 {
  amount: Decimal!
  currencyCode: CurrencyCode!
}

enum CurrencyCode {
  USD
  EUR
  GBP
  CAD
  AUD
  JPY
  # Add more as needed
}

enum OrderDisplayFinancialStatus {
  PENDING
  AUTHORIZED
  PARTIALLY_PAID
  PAID
  PARTIALLY_REFUNDED
  REFUNDED
  VOIDED
}

enum OrderDisplayFulfillmentStatus {
  UNFULFILLED
  PARTIALLY_FULFILLED
  FULFILLED
  RESTOCKED
  PENDING_FULFILLMENT
  ON_HOLD
  SCHEDULED
}

type MailingAddress {
  firstName: String
  lastName: String
  address1: String
  address2: String
  city: String
  province: String
  provinceCode: String
  country: String
  countryCode: String
  zip: String
  phone: String
  company: String
  latitude: Float
  longitude: Float
}

type LineItemConnection {
  edges: [LineItemEdge!]!
  pageInfo: PageInfo!
}

type LineItemEdge {
  cursor: String!
  node: LineItem!
}

type LineItem {
  id: ID!
  name: String!
  quantity: Int!
  sku: String
  title: String!
  variantTitle: String
  fulfillableQuantity: Int!
  fulfillmentStatus: String
  originalUnitPriceSet: MoneyBag!
  discountedUnitPriceSet: MoneyBag!
  taxLines: [TaxLine!]!
}

type TaxLine {
  title: String!
  rate: Float!
  priceSet: MoneyBag!
}

type Attribute {
  key: String!
  value: String
}
"""

            with open("graphql/schema.graphql", "w") as f:
                f.write(minimal_schema)
            print("Created minimal schema at graphql/schema.graphql")

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
