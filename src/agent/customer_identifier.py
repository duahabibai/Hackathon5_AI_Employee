import hashlib
import re
from typing import Optional, Dict, Union

class CustomerIdentifier:
    """
    Module to identify and normalize customer identity across different channels
    (email, phone, etc.) to maintain consistent conversation history.
    """

    def __init__(self):
        self.customer_cache = {}

    def normalize_identifier(self, identifier: str, id_type: str) -> str:
        """
        Normalize different forms of customer identifiers to a consistent format.

        Args:
            identifier: The raw identifier (email, phone, etc.)
            id_type: Type of identifier ('email', 'phone', 'id')

        Returns:
            A normalized, consistent identifier
        """
        if id_type == 'email':
            return self._normalize_email(identifier)
        elif id_type == 'phone':
            return self._normalize_phone(identifier)
        else:
            return str(identifier).strip().lower()

    def _normalize_email(self, email: str) -> str:
        """Normalize email addresses."""
        if not email:
            return ""

        email = email.strip().lower()
        # Remove extra whitespace and normalize
        return re.sub(r'\s+', '', email)

    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone numbers to a consistent format."""
        if not phone:
            return ""

        # Remove all non-digit characters
        digits_only = re.sub(r'\D', '', phone)

        # Handle common formats (remove country code if present)
        if len(digits_only) == 11 and digits_only.startswith('1'):
            # US number with country code
            digits_only = digits_only[1:]
        elif len(digits_only) == 10:
            # US number without country code
            pass
        # For other countries, we'll just clean the digits

        return digits_only

    def create_unified_customer_id(self, email: Optional[str] = None,
                                 phone: Optional[str] = None,
                                 external_id: Optional[str] = None) -> str:
        """
        Create a unified customer ID based on available identifiers.
        Attempts to link different identifiers to the same customer.
        """
        # First, try to find an existing customer that matches ANY of these identifiers
        existing_id = self.get_customer_by_any_id(email, phone, external_id)
        if existing_id:
            # Update existing customer data with any new identifiers
            customer_data = self.customer_cache[existing_id]
            if email and not customer_data.get('email'):
                customer_data['email'] = email
            if phone and not customer_data.get('phone'):
                customer_data['phone'] = phone
            if external_id and not customer_data.get('external_id'):
                customer_data['external_id'] = external_id
            return existing_id

        identifiers = []

        if email:
            normalized_email = self.normalize_identifier(email, 'email')
            identifiers.append(f"email:{normalized_email}")

        if phone:
            normalized_phone = self.normalize_identifier(phone, 'phone')
            identifiers.append(f"phone:{normalized_phone}")

        if external_id:
            normalized_external = self.normalize_identifier(external_id, 'id')
            identifiers.append(f"external:{normalized_external}")

        # If no identifiers provided, return a default/random one
        if not identifiers:
            import uuid
            return hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()[:16]

        # Sort identifiers to ensure consistent hashing
        identifiers.sort()
        identifier_string = "|".join(identifiers)

        # Create a hash-based customer ID
        customer_hash = hashlib.sha256(identifier_string.encode()).hexdigest()[:16]

        # Store mapping for potential future reference
        self.customer_cache[customer_hash] = {
            'email': email,
            'phone': phone,
            'external_id': external_id,
            'identifier_string': identifier_string
        }

        return customer_hash

    def get_customer_by_any_id(self, email: Optional[str] = None,
                              phone: Optional[str] = None,
                              external_id: Optional[str] = None) -> Optional[str]:
        """
        Try to find an existing customer ID based on any provided identifier.
        """
        for customer_id, customer_data in self.customer_cache.items():
            if email and customer_data.get('email') and \
               self.normalize_identifier(customer_data['email'], 'email') == self.normalize_identifier(email, 'email'):
                return customer_id

            if phone and customer_data.get('phone') and \
               self.normalize_identifier(customer_data['phone'], 'phone') == self.normalize_identifier(phone, 'phone'):
                return customer_id

            if external_id and customer_data.get('external_id') and \
               customer_data['external_id'] == external_id:
                return customer_id

        return None


if __name__ == "__main__":
    ci = CustomerIdentifier()

    # Test with email
    customer_id1 = ci.create_unified_customer_id(email="john.doe@example.com")
    print(f"Customer ID from email: {customer_id1}")

    # Test with phone
    customer_id2 = ci.create_unified_customer_id(phone="+1-234-567-8900")
    print(f"Customer ID from phone: {customer_id2}")

    # Test linking same customer via different channels
    customer_id3 = ci.create_unified_customer_id(email="john.doe@example.com", phone="234-567-8900")
    print(f"Customer ID from email+phone: {customer_id3}")
    print(f"Same customer? {customer_id1 == customer_id3}")