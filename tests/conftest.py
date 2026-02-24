import pytest
import sys
import os
from unittest.mock import MagicMock

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

@pytest.fixture
def mock_gemini_response():
    """Fixture that returns a mock Gemini response object."""
    mock_response = MagicMock()
    mock_response.text = "This is a mocked response from Gemini."
    return mock_response

@pytest.fixture
def mock_genai(monkeypatch, mock_gemini_response):
    """Fixture to mock google.generativeai module."""
    mock_genai_module = MagicMock()
    
    # Mock the GenerativeModel class and its generate_content method
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_gemini_response
    
    mock_genai_module.GenerativeModel.return_value = mock_model
    
    # Apply the patch
    monkeypatch.setattr("google.generativeai", mock_genai_module)
    monkeypatch.setattr("src.agent.core_agent.genai", mock_genai_module)
    
    return mock_genai_module
