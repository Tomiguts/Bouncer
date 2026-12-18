from uagents import Agent, Context

from protocols import protocol, self_test

agent = Agent()


@agent.on_event("startup")
async def startup(ctx: Context):
    await self_test(ctx)


agent.include(protocol, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
