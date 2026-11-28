using NUnit.Framework;

public class CoreTests
{
    [Test] public void Max() => Assert.AreEqual(100, new Game.Health().Max);
}
