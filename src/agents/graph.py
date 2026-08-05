from langgraph.graph import END, StateGraph

from src.agents.delivery_agent import DeliveryAgent
from src.agents.order_seller_agent import OrderSellerAgent
from src.agents.payment_agent import PaymentAgent
from src.agents.policy_agent import PolicyAgent
from src.agents.state import AgentState
from src.agents.verifier_agent import VerifierAgent
from src.data_loader import DataLoader

# Initialize agents and singletons
data_loader = DataLoader()
order_seller_agent = OrderSellerAgent()
payment_agent = PaymentAgent()
delivery_agent = DeliveryAgent()
policy_agent = PolicyAgent()
verifier_agent = VerifierAgent()


def load_data_node(state: AgentState) -> dict:
    case_input = state["case_input"]
    order_id = case_input.customer_request.claimed_order_id
    order_context = data_loader.get_order_context(order_id)
    return {"order_context": order_context}


def analyze_order_seller_node(state: AgentState) -> dict:
    order_context = state["order_context"]
    order_seller_res = order_seller_agent.analyze(order_context)
    return {"order_seller_res": order_seller_res}


def analyze_payment_node(state: AgentState) -> dict:
    order_context = state["order_context"]
    payment_res = payment_agent.analyze(order_context)
    return {"payment_res": payment_res}


def analyze_delivery_node(state: AgentState) -> dict:
    order_context = state["order_context"]
    order_seller_res = state["order_seller_res"]
    delivery_res = delivery_agent.analyze(order_context, order_seller_res)
    return {"delivery_res": delivery_res}


def evaluate_policy_node(state: AgentState) -> dict:
    order_seller_res = state["order_seller_res"]
    payment_res = state["payment_res"]
    delivery_res = state["delivery_res"]
    policy_res = policy_agent.evaluate(order_seller_res, payment_res, delivery_res)
    return {"policy_res": policy_res}


def verify_and_build_node(state: AgentState) -> dict:
    case_input = state["case_input"]
    case_id = case_input.case_id
    order_id = case_input.customer_request.claimed_order_id
    order_seller_res = state["order_seller_res"]
    payment_res = state["payment_res"]
    policy_res = state["policy_res"]
    case_output = verifier_agent.verify_and_build(
        case_id=case_id,
        order_id=order_id,
        order_seller=order_seller_res,
        payment=payment_res,
        policy_res=policy_res,
    )
    return {"case_output": case_output}


def build_graph() -> StateGraph:
    """Build LangGraph pipeline."""
    graph_builder = StateGraph(AgentState)

    # Add nodes
    graph_builder.add_node("load_data", load_data_node)
    graph_builder.add_node("analyze_order_seller", analyze_order_seller_node)
    graph_builder.add_node("analyze_payment", analyze_payment_node)
    graph_builder.add_node("analyze_delivery", analyze_delivery_node)
    graph_builder.add_node("evaluate_policy", evaluate_policy_node)
    graph_builder.add_node("verify_and_build", verify_and_build_node)

    # Edges
    graph_builder.set_entry_point("load_data")
    graph_builder.add_edge("load_data", "analyze_order_seller")
    graph_builder.add_edge("analyze_order_seller", "analyze_payment")
    graph_builder.add_edge("analyze_payment", "analyze_delivery")
    graph_builder.add_edge("analyze_delivery", "evaluate_policy")
    graph_builder.add_edge("evaluate_policy", "verify_and_build")
    graph_builder.add_edge("verify_and_build", END)

    return graph_builder.compile()


graph = build_graph()
