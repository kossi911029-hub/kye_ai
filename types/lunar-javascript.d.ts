// lunar-javascript는 타입 정의를 제공하지 않아 사용하는 부분만 느슨하게 선언한다.
declare module "lunar-javascript" {
  /* eslint-disable @typescript-eslint/no-explicit-any */
  export const Solar: any;
  export const Lunar: any;
  export const LunarUtil: any;
}
